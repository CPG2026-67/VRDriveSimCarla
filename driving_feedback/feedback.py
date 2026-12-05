"""
feedback.py
Turns detected events into a popup message and (optionally) speech.
Voice uses pyttsx3, which runs fully offline (no API key / internet needed).
"""

import collections
import math
import os
import queue
import textwrap
import threading
import time

# Dict order is priority: when several events are active, the first one is spoken.
EVENT_MESSAGES = {
    "collision": {
        "title": "COLLISION DETECTED",
        "text": "Collision. Slow down and check around you.",
    },
    "lane_departure": {
        "title": "MAINTAIN YOUR LANE",
        "text": "Drifting {side}. Steer back to the lane center.",
    },
    "overspeeding": {
        "title": "SLOW DOWN",
        "text": "You are faster than the traffic around you. Ease off.",
    },
    "aggressive_steering": {
        "title": "STEER SMOOTHLY",
        "text": "Steer more gently at this speed.",
    },
    "harsh_braking": {
        "title": "BRAKE EARLIER",
        "text": "Brake earlier and more gently.",
    },
}

# Pacing. Chosen defaults, not tuned in a user study; adjust after test drives.
GAP_S = 3.0  # silence after a line ends, so the driver can act on it
REPEAT_S = 15.0  # the same advice is not repeated sooner than this
HOLD_S = 0.5  # a condition must last 5 ticks before it is spoken; collisions are instant
CHARS_PER_S = 15  # rough espeak speed at rate 200, for timing when the voice is off
SHOW_S = 6.0  # how long the subtitle window keeps the current line up


class SubtitleWindow:
    """Shows each spoken line on the PC screen. The caller pumps it from its own loop.

    Uses pygame, already installed for manual_control.py. Tk from conda-forge was
    tried first, but its Linux build for Python 3.10 has no scalable fonts.
    """

    def __init__(self) -> None:
        os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
        import pygame  # here, so text-only runs never open a window

        self._pygame = pygame
        pygame.display.init()
        pygame.font.init()
        self._screen = pygame.display.set_mode((900, 240))
        pygame.display.set_caption("Driving instructor")
        self._fonts = [pygame.font.Font(None, size) for size in (48, 34, 24)]
        self._lines = collections.deque(maxlen=4)
        self._current = None
        self._shown_at = 0.0
        self.pump()

    def show(self, title: str, text: str) -> None:
        """Puts a line up large and adds it to the recent list."""
        self._lines.appendleft(f"{time.strftime('%H:%M:%S')}  {text}")
        self._current = (title, text)
        self._shown_at = time.time()

    def pump(self) -> None:
        """Redraws the window. Call it every tick from the thread that made it."""
        if self._screen is None:
            return
        pg = self._pygame
        if any(event.type == pg.QUIT for event in pg.event.get()):
            pg.display.quit()
            self._screen = None
            return
        if self._current and time.time() - self._shown_at > SHOW_S:
            self._current = None

        rows = []  # (font, colour, text)
        if self._current:
            title, text = self._current
            rows.append((0, (255, 204, 0), title))
            rows += [(1, (255, 255, 255), line) for line in textwrap.wrap(text, 48)]
        rows += [(2, (140, 140, 140), line) for line in self._lines]

        self._screen.fill((0, 0, 0))
        y = 16
        for font, colour, text in rows:
            image = self._fonts[font].render(text, True, colour)
            self._screen.blit(image, (20, y))
            y += image.get_height() + 6
        pg.display.flip()


class FeedbackManager:
    def __init__(self, use_voice=True, use_popup=True, use_gui=False):
        self.use_voice = use_voice
        self.use_popup = use_popup
        self._window = None
        if use_gui:
            try:
                self._window = SubtitleWindow()
            except (ImportError, RuntimeError) as e:  # pygame.error is a RuntimeError
                print(f"[FeedbackManager] No subtitle window: {e}")
        self._last_fired = {}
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
                print(f"\n[FeedbackManager] VOICE OFF, text only: {self.voice_error}\n"
                      f"[FeedbackManager] On Linux install espeak-ng "
                      f"(sudo pacman -S espeak-ng, or sudo apt install espeak-ng).\n")
                if self._window:
                    self._window.show("VOICE OFF", f"Text only. {self.voice_error}")

    def _speech_worker(self) -> None:
        """Owns the speech engine, because runAndWait() blocks its thread."""
        try:
            import pyttsx3
            engine = pyttsx3.init()
            self._ready.set()
            while True:
                engine.say(self._speech.get())
                self._busy = True
                engine.runAndWait()
                self._busy = False
                # Only ever extend the quiet time. pyttsx3 2.99's espeak driver returns
                # from the first runAndWait() before the audio ends, and the estimate
                # made in handle_events covers that.
                self._quiet_until = max(self._quiet_until, time.time() + GAP_S)
        except Exception as e:  # pyttsx3 drivers raise many different errors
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
        text = EVENT_MESSAGES[event]["text"].format(side=side)
        self._last_fired[event] = now
        self._quiet_until = now + len(text) / CHARS_PER_S + GAP_S
        self._show_popup(title, text)
        if self._window:
            self._window.show(title, text)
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
