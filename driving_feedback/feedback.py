"""
feedback.py
Turns detected events into a popup message and (optionally) speech.
Voice uses pyttsx3, which runs fully offline (no API key / internet needed).
"""

import queue
import threading
import time

EVENT_MESSAGES = {
    "overspeeding": {
        "title": "SLOW DOWN",
        "text": "You are driving significantly faster than nearby traffic.",
    },
    "lane_departure": {
        "title": "MAINTAIN YOUR LANE",
        "text": "You are drifting away from the lane center.",
    },
    "harsh_braking": {
        "title": "BRAKE EARLIER",
        "text": "You are braking harder than necessary. Anticipate traffic sooner.",
    },
    "aggressive_steering": {
        "title": "STEER SMOOTHLY",
        "text": "Your steering input is too sharp for the current speed.",
    },
    "collision": {
        "title": "COLLISION DETECTED",
        "text": "Contact with another object was detected.",
    },
}

# Minimum gap (seconds) between repeated popups/voice lines for the SAME
# event, so a persistent condition doesn't spam feedback every 100 ms.
COOLDOWN_SECONDS = 5.0


class FeedbackManager:
    def __init__(self, use_voice=True, use_popup=True):
        self.use_voice = use_voice
        self.use_popup = use_popup
        self._last_fired = {}
        # Only one message can wait. The rest are text only, so advice isn't
        # spoken late. This can drop a collision message; use a priority queue
        # if that matters.
        self._speech = queue.Queue(maxsize=1)

        if self.use_voice:
            threading.Thread(target=self._speech_worker, daemon=True).start()

    def _speech_worker(self) -> None:
        """Owns the speech engine, because runAndWait() blocks its thread."""
        try:
            import pyttsx3
            engine = pyttsx3.init()
            while True:
                engine.say(self._speech.get())
                engine.runAndWait()
        except Exception as e:  # pyttsx3 drivers raise many different errors
            self.use_voice = False
            print(f"[FeedbackManager] Voice disabled, text only: {e}")

    def _on_cooldown(self, event):
        last = self._last_fired.get(event, 0)
        return (time.time() - last) < COOLDOWN_SECONDS

    def _mark_fired(self, event):
        self._last_fired[event] = time.time()

    def handle_events(self, events):
        for event in events:
            if event not in EVENT_MESSAGES:
                continue
            if self._on_cooldown(event):
                continue

            message = EVENT_MESSAGES[event]
            self._show_popup(message)
            self._speak(message["text"])
            self._mark_fired(event)

    def _show_popup(self, message):
        if not self.use_popup:
            return
        # Console fallback popup. Swap this for a CARLA HUD draw_string call
        # or an on-screen overlay once the simulator UI hook is wired up.
        print(f"\n⚠️  {message['title']}\n   {message['text']}\n")

    def _speak(self, text: str) -> None:
        if not self.use_voice:
            return
        try:
            self._speech.put_nowait(text)
        except queue.Full:
            pass  # already printed by _show_popup
