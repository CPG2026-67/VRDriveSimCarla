"""
feedback.py
Turns detected events into a popup message and (optionally) speech.
Voice uses Piper, a neural voice that runs fully offline (no API key or internet).
"""

import collections
import functools
import math
import os
import queue
import random
import textwrap
import threading
import time
from pathlib import Path
from typing import Callable, Optional, Tuple

# Dict order is priority: when several events are active, the first one is spoken.
EVENT_MESSAGES = {
    "collision": {
        "title": "COLLISION DETECTED",
        "lines": [
            "Whoa, that was contact. Slow down and have a look around.",
            "You hit something there. Ease off and check around you.",
        ],
    },
    "lane_departure": {
        "title": "MAINTAIN YOUR LANE",
        "lines": [
            "You're drifting {side}, ease back into your lane.",
            "Bit close to the {side} line there, bring it back to the middle.",
            "Watch your lane, you're wandering to the {side}.",
        ],
    },
    "overspeeding": {
        "title": "SLOW DOWN",
        "lines": [
            "You're quicker than the traffic around you, ease off a little.",
            "Easy on the gas, you're going faster than everyone else.",
        ],
    },
    "aggressive_steering": {
        "title": "STEER SMOOTHLY",
        "lines": [
            "Gentle on the wheel, smaller movements at this speed.",
            "That was a sharp turn. Try to steer a bit more smoothly.",
        ],
    },
    "harsh_braking": {
        "title": "BRAKE EARLIER",
        "lines": [
            "That was a hard stop. Try braking a bit earlier next time.",
            "Easy on the brakes, start slowing down sooner.",
        ],
    },
}

# Pacing. Chosen defaults, not tuned in a user study; adjust after test drives.
GAP_S = 3.0  # silence after a line ends, so the driver can act on it
REPEAT_S = 15.0  # the same advice is not repeated sooner than this
HOLD_S = 0.5  # a condition must last 5 ticks before it is spoken; collisions are instant
CHARS_PER_S = 15  # alba speaks about 17 a second; erring slow keeps the gap
SHOW_S = 6.0  # how long the subtitle window keeps the current line up

# Downloaded by `pixi run voice`, not committed. Picked by ear from three Piper
# voices; the dataset is CC BY 4.0.
VOICE_MODEL = Path(__file__).resolve().parent / "voices" / "en_GB-alba-medium.onnx"


class Subtitles:
    """The line being spoken and the last few before it, for whoever draws them.

    show() may be called from any thread; it only swaps a tuple and appends to a deque.
    """

    def __init__(self) -> None:
        self.recent = collections.deque(maxlen=4)
        self._current = None  # (title, text, shown_at)

    def show(self, title: str, text: str) -> None:
        """Puts a line up large and adds it to the recent list."""
        self.recent.appendleft(f"{time.strftime('%H:%M:%S')}  {text}")
        self._current = (title, text, time.time())

    def current(self) -> Optional[Tuple[str, str]]:
        """The (title, text) still on screen, or None once SHOW_S has passed."""
        line = self._current
        if line is None or time.time() - line[2] > SHOW_S:
            return None
        return line[:2]


class SubtitleWindow(Subtitles):
    """Shows each spoken line in its own window. The caller pumps it from its own loop.

    Uses pygame, already installed for manual_control.py. Tk from conda-forge was
    tried first, but its Linux build for Python 3.10 has no scalable fonts.
    """

    def __init__(self) -> None:
        super().__init__()
        os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
        import pygame  # here, so text-only runs never open a window

        self._pygame = pygame
        pygame.display.init()
        pygame.font.init()
        self._screen = pygame.display.set_mode((900, 240))
        pygame.display.set_caption("Driving instructor")
        self._fonts = [pygame.font.Font(None, size) for size in (48, 34, 24)]
        self.pump()

    def pump(self) -> None:
        """Redraws the window. Call it every tick from the thread that made it."""
        if self._screen is None:
            return
        pg = self._pygame
        if any(event.type == pg.QUIT for event in pg.event.get()):
            pg.display.quit()
            self._screen = None
            return

        rows = []  # (font, colour, text)
        line = self.current()
        if line:
            title, text = line
            rows.append((0, (255, 204, 0), title))
            rows += [(1, (255, 255, 255), line) for line in textwrap.wrap(text, 48)]
        rows += [(2, (140, 140, 140), line) for line in self.recent]

        self._screen.fill((0, 0, 0))
        y = 16
        for font, colour, text in rows:
            image = self._fonts[font].render(text, True, colour)
            self._screen.blit(image, (20, y))
            y += image.get_height() + 6
        pg.display.flip()


class FeedbackManager:
    def __init__(self, use_voice=True, use_popup=True, use_gui=False, subtitles=None):
        """Sets up feedback.

        Args:
            use_voice: Speak lines with Piper.
            use_popup: Print lines to the terminal.
            use_gui: Open a subtitle window. Ignored when subtitles is given.
            subtitles: A Subtitles that someone else draws, e.g. the driver window.
        """
        self.use_voice = use_voice
        self.use_popup = use_popup
        self._window = None
        if use_gui and subtitles is None:
            try:
                self._window = subtitles = SubtitleWindow()
            except (ImportError, RuntimeError) as e:  # pygame.error is a RuntimeError
                print(f"[FeedbackManager] No subtitle window: {e}")
        self._subtitles = subtitles
        self._last_fired = {}
        self._last_line = {}
        self._since = {}
        self._quiet_until = 0.0
        self._busy = False
        # Lines are only queued while the engine is idle, except a collision,
        # which may wait behind the current line. So nothing is spoken late.
        self._speech = queue.Queue(maxsize=1)
        self._ready = threading.Event()
        self.voice_error = None

        if self.use_voice:
            threading.Thread(target=self._speech_worker, daemon=True).start()
            # Wait for the engine here, so a failure is reported at startup and
            # not later from the worker, where it scrolls away under the popups.
            self._ready.wait(3)
            if self.voice_error:
                print(f"\n[FeedbackManager] VOICE OFF, text only: {self.voice_error}\n")
                if self._subtitles:
                    self._subtitles.show("VOICE OFF", f"Text only. {self.voice_error}")

    @staticmethod
    def _load_voice() -> Callable[[str], None]:
        """Loads the Piper voice and returns speak(text), which blocks until the line ends."""
        if not VOICE_MODEL.exists():
            raise FileNotFoundError(f"no voice model at {VOICE_MODEL}, run: pixi run voice")
        os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
        import pygame
        from piper import PiperVoice

        voice = PiperVoice.load(str(VOICE_MODEL))
        # pygame.init() elsewhere starts the mixer at 44.1 kHz, and init() is then a
        # no-op, so the voice would play at double speed. Nothing else uses the mixer.
        pygame.mixer.quit()
        pygame.mixer.init(frequency=voice.config.sample_rate, size=-16, channels=1)

        @functools.lru_cache(maxsize=None)  # only a few dozen distinct lines exist
        def render(text: str) -> "pygame.mixer.Sound":
            audio = b"".join(chunk.audio_int16_bytes for chunk in voice.synthesize(text))
            return pygame.mixer.Sound(buffer=audio)

        def speak(text: str) -> None:
            channel = render(text).play()
            while channel.get_busy():
                time.sleep(0.02)

        return speak

    def _speech_worker(self) -> None:
        """Owns the voice, because speaking blocks its thread."""
        try:
            speak = self._load_voice()
            self._ready.set()
            while True:
                text = self._speech.get()
                self._busy = True
                speak(text)
                self._busy = False
                # Only ever extend the quiet time set in handle_events, in case an
                # engine returns before its audio ends.
                self._quiet_until = max(self._quiet_until, time.time() + GAP_S)
        except Exception as e:  # piper, onnxruntime and pygame raise many error types
            self.use_voice = False
            self.voice_error = str(e) or type(e).__name__
            if self._ready.is_set():  # failed mid-session; startup failures print in __init__
                print(f"[FeedbackManager] Voice disabled, text only: {self.voice_error}")
            self._ready.set()

    def handle_events(self, events, telemetry=None, now=None):
        """Speaks at most one event, if it is held, not repeated and the driver had a break.

        Args:
            events: Event names active this tick.
            telemetry: Player telemetry for this tick, used to word some messages.
            now: Current time in seconds; tests pass it in.
        """
        if self._window:
            self._window.pump()
        now = time.time() if now is None else now
        # Start time of each event that has been active on every tick since.
        self._since = {e: self._since.get(e, now) for e in events}

        for event in EVENT_MESSAGES:
            started = self._since.get(event)
            if started is None or now - self._last_fired.get(event, -math.inf) < REPEAT_S:
                continue
            if event == "collision" or now - started >= HOLD_S:
                break
        else:
            return

        if event != "collision" and (self._busy or now < self._quiet_until):
            return
        title = EVENT_MESSAGES[event]["title"]
        # Positive lane offset is right of center, see telemetry.get_lane_offset.
        side = "right" if (telemetry or {}).get("lane_offset", 0) > 0 else "left"
        # Never the same phrasing twice in a row, so repeats sound less canned.
        lines = [x for x in EVENT_MESSAGES[event]["lines"] if x != self._last_line.get(event)]
        self._last_line[event] = random.choice(lines)
        text = self._last_line[event].format(side=side)
        self._last_fired[event] = now
        self._quiet_until = now + len(text) / CHARS_PER_S + GAP_S
        self._show_popup(title, text)
        if self._subtitles:
            self._subtitles.show(title, text)
        self._speak(text)

    def _show_popup(self, title: str, text: str) -> None:
        if not self.use_popup:
            return
        # The subtitle window is on the PC screen, not in the headset. Lines for
        # the headset need the Unreal side, which this Python client can't draw on.
        print(f"\n⚠️  {title}\n   {text}\n")

    def _speak(self, text: str) -> None:
        if not self.use_voice:
            return
        try:
            self._speech.put_nowait(text)
        except queue.Full:
            pass  # only when a collision follows a collision; already printed
