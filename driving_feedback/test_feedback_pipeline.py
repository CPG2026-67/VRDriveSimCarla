"""
test_feedback_pipeline.py
Offline checks for the combined session. No CARLA server, client or speech
engine is needed: python test_feedback_pipeline.py
"""

import os
import sys
import tempfile
import threading
import time
import types
from unittest import mock

# Stand-ins for the two packages that need a server or a speech engine.
fake_carla = types.ModuleType("carla")
fake_carla.World = fake_carla.Vehicle = fake_carla.Client = object
sys.modules["carla"] = fake_carla

from carla_connection import CarlaConnection  # noqa: E402
from event_detector import detect_events  # noqa: E402
import feedback  # noqa: E402
from feedback import FeedbackManager  # noqa: E402
from report import build_report  # noqa: E402
from run_session import get_or_spawn_hero  # noqa: E402


def report(event_rows: list, speeds: list = None) -> tuple:
    """(text, score, counts) for a log with one row per 0.1 s."""
    speeds = speeds or [30] * len(event_rows)
    with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as f:
        f.write("timestamp,player_speed,events\n")
        f.writelines(f"{i / 10},{speeds[i]},{events}\n" for i, events in enumerate(event_rows))
    try:
        return build_report(f.name, 60)
    finally:
        os.unlink(f.name)


def score(event_rows: list, speeds: list = None) -> int:
    return report(event_rows, speeds)[1]


def telemetry(**changes) -> dict:
    """A car cruising cleanly, with the given readings changed."""
    clean = {"speed": 30, "steering": 0, "brake": 0, "lane_offset": 0, "decel": 0,
             "lateral_accel": 0, "lane_margin": 0.8, "in_junction": False}
    return {**clean, **changes}


def events_for(npc=30, **changes) -> list:
    return detect_events(telemetry(**changes), {"avg_speed": npc})


def fake_world(*roles: str) -> mock.Mock:
    vehicles = [mock.Mock(attributes={"role_name": role}) for role in roles]
    world = mock.Mock()
    world.get_actors.return_value.filter.return_value = vehicles
    world.vehicles = vehicles
    return world


def raises_runtime_error(func) -> bool:
    try:
        func()
    except RuntimeError:
        return True
    return False


def test_report_counts_sustained_events_once() -> None:
    held = 6  # rows, 0.0 to 0.5 s
    assert score(["overspeeding"] * 200) == 95
    assert score(["overspeeding"] * held + [""] + ["overspeeding"] * held) == 90
    assert score((["lane_departure"] * 5 + [""]) * 10) == 100, "scored 0.4 s flickers"
    # A second event starting must not recount the one already in progress.
    assert score(["overspeeding"] * held + ["overspeeding|harsh_braking"] * held) == 93
    assert score(["lane_departure|aggressive_steering"] * held) == 95


def test_one_crash_counts_once() -> None:
    burst = ["collision", "", "", "collision"] + ["collision"] * 20
    assert report(burst)[2]["collision"] == 1
    assert report(["collision"] + [""] * 40 + ["collision"])[2]["collision"] == 2


def test_collisions_while_standing_are_not_scored() -> None:
    assert score(["", "collision"], [0, 0]) == 100
    # Moving just before the hit, stopped dead on the row that logs it.
    assert score(["", "collision"], [30, 0]) == 75


def test_only_the_hero_is_monitored() -> None:
    connection = CarlaConnection.__new__(CarlaConnection)
    connection.world = fake_world("autopilot", "hero")
    assert connection.find_player_vehicle() is connection.world.vehicles[1]
    for roles in [(), ("autopilot", "autopilot"), ("hero", "hero")]:
        connection.world = fake_world(*roles)
        assert raises_runtime_error(connection.find_player_vehicle), roles


def test_session_reuses_one_hero() -> None:
    world = fake_world("autopilot", "hero")
    assert get_or_spawn_hero(world, "vehicle.*") == (world.vehicles[1], False)
    world.try_spawn_actor.assert_not_called()
    assert raises_runtime_error(lambda: get_or_spawn_hero(fake_world("hero", "hero"), "vehicle.*"))


def test_speeding_compares_with_moving_traffic() -> None:
    def speeding(player: float, npc) -> bool:
        return "overspeeding" in events_for(npc, speed=player)

    assert speeding(61, 50) and not speeding(60, 50) and not speeding(90, None)
    assert speeding(26, 15) and not speeding(48, 14) and not speeding(16, 0)
    # Known gap in the NPC-only rule.
    assert not speeding(120, 120)


def test_faults_come_from_what_the_car_does() -> None:
    assert events_for() == []
    # Pedal and wheel hard over, but the car is barely reacting.
    assert events_for(brake=1.0, steering=0.9) == []
    assert events_for(decel=4.0) == ["harsh_braking"]
    assert events_for(decel=-6.0) == [], "hard acceleration is not braking"
    assert events_for(lateral_accel=4.0) == ["aggressive_steering"]


def test_lane_departure_needs_a_wheel_over_the_line() -> None:
    assert events_for(lane_offset=0.7) == []
    assert events_for(lane_offset=-0.9) == ["lane_departure"]
    assert events_for(lane_offset=0.9, in_junction=True) == []


def test_slow_speech_does_not_block() -> None:
    speaking, release = threading.Event(), threading.Event()
    threads = set()

    def load_voice() -> callable:
        threads.add(threading.get_ident())
        return speak

    def speak(text: str) -> None:
        threads.add(threading.get_ident())
        speaking.set()
        release.wait(5)

    with mock.patch.object(FeedbackManager, "_load_voice", staticmethod(load_voice)):
        manager = FeedbackManager(use_popup=False)
        manager.handle_events(["overspeeding"], now=0)
        manager.handle_events(["overspeeding"], now=1)
        assert speaking.wait(2), "speech never started"

        start = time.time()
        manager.handle_events(["harsh_braking", "lane_departure"], now=1.1)
        manager.handle_events(["harsh_braking", "lane_departure"], now=2)
        assert manager._speech.qsize() == 0, "queued a line while another was playing"
        manager.handle_events(["harsh_braking", "lane_departure", "collision"], now=2.1)
        assert time.time() - start < 0.1, "speech blocked the monitoring loop"
        assert manager._speech.qsize() == 1, "a collision should wait behind the current line"
        assert len(threads) == 1 and threading.get_ident() not in threads
        release.set()


def test_worker_never_shortens_the_gap() -> None:
    # An engine that returns before its audio ends, like pyttsx3 2.99 with espeak did.
    speak = mock.Mock()
    with mock.patch.object(FeedbackManager, "_load_voice", staticmethod(lambda: speak)):
        manager = FeedbackManager(use_popup=False)
        start = time.time()
        manager.handle_events(["collision"])
        deadline = start + 2
        while not speak.called and time.time() < deadline:
            time.sleep(0.01)
        time.sleep(0.05)  # let the worker update the quiet time
    shortest = min(len(line) for line in feedback.EVENT_MESSAGES["collision"]["lines"])
    assert manager._quiet_until >= start + shortest / feedback.CHARS_PER_S + feedback.GAP_S


def run(manager: FeedbackManager, events: list, start: int, stop: int) -> None:
    """Feeds the same events for ticks start..stop-1, 10 ticks a second."""
    for tick in range(start, stop):
        manager.handle_events(events, now=tick / 10)


def spoken_lines() -> tuple:
    """A text-only manager and the (title, time) of every line it speaks."""
    manager = FeedbackManager(use_voice=False, use_popup=False)
    said = []
    manager._show_popup = lambda title, text: said.append((title, max(manager._last_fired.values())))
    return manager, said


def test_voice_is_paced() -> None:
    manager, said = spoken_lines()
    run(manager, ["lane_departure"], 0, 4)
    run(manager, [], 4, 5)
    assert said == [], "a 0.4 s flicker was spoken"
    run(manager, ["lane_departure"], 5, 11)
    assert said == [("MAINTAIN YOUR LANE", 1.0)], said

    run(manager, ["lane_departure", "overspeeding"], 11, 40)
    assert len(said) == 1, "spoke again inside the gap"
    run(manager, ["collision", "overspeeding"], 40, 41)
    assert said[-1] == ("COLLISION DETECTED", 4.0), "a collision must skip the gap"

    run(manager, ["overspeeding"], 41, 300)
    slow = [t for title, t in said if title == "SLOW DOWN"]
    assert len(slow) == 2 and slow[0] >= 4.0 + feedback.GAP_S, said
    assert slow[1] - slow[0] >= feedback.REPEAT_S, "repeated the same advice too soon"


def test_lane_message_names_the_side() -> None:
    for offset, side in [(0.8, "right"), (-0.8, "left")]:
        manager = FeedbackManager(use_voice=False, use_popup=False)
        texts = []
        manager._show_popup = lambda title, text: texts.append(text)
        for tick in range(6):
            manager.handle_events(["lane_departure"], {"lane_offset": offset}, now=tick / 10)
        other = "left" if side == "right" else "right"
        assert len(texts) == 1 and side in texts[0] and other not in texts[0], texts


def test_repeats_use_a_different_phrasing() -> None:
    manager = FeedbackManager(use_voice=False, use_popup=False)
    texts = []
    manager._show_popup = lambda title, text: texts.append(text)
    for second in range(0, 200, 20):  # past both the gap and the repeat cooldown
        manager.handle_events(["collision"], now=second)
        manager.handle_events([], now=second + 1)
    assert len(texts) == 10
    assert all(a != b for a, b in zip(texts, texts[1:])), texts


def test_no_display_means_no_window() -> None:
    pygame = mock.Mock()
    pygame.display.init.side_effect = RuntimeError("No available video device")
    with mock.patch.dict(sys.modules, {"pygame": pygame}):
        manager = FeedbackManager(use_voice=False, use_popup=False, use_gui=True)
    assert manager._window is None
    manager.handle_events(["collision"], now=0)


def test_lines_go_to_given_subtitles() -> None:
    subtitles = feedback.Subtitles()
    with mock.patch.object(feedback, "SubtitleWindow") as window:
        manager = FeedbackManager(use_voice=False, use_popup=False, use_gui=True,
                                  subtitles=subtitles)
    window.assert_not_called()
    with mock.patch("time.time", return_value=100.0):
        manager.handle_events(["collision"], now=100.0)
        assert subtitles.current()[0] == "COLLISION DETECTED"
    with mock.patch("time.time", return_value=100.0 + feedback.SHOW_S + 0.1):
        assert subtitles.current() is None
    assert len(subtitles.recent) == 1


def test_most_serious_event_is_spoken_first() -> None:
    manager, said = spoken_lines()
    run(manager, ["harsh_braking", "overspeeding"], 0, 6)
    assert [title for title, _ in said] == ["SLOW DOWN"]


def test_missing_speech_falls_back_to_text() -> None:
    missing = feedback.VOICE_MODEL.with_name("not-downloaded.onnx")
    with mock.patch.object(feedback, "VOICE_MODEL", missing):
        manager = FeedbackManager(use_popup=False)
        # Known by the time the constructor returns, so it can be reported at startup.
        assert not manager.use_voice and "pixi run voice" in manager.voice_error
        manager.handle_events(["collision"])


def test_a_collision_fails_the_drive() -> None:
    text, points, _ = report(["collision"])
    assert points == 75 and "Overall: Fail (collision)" in text, text


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print(f"ok  {name}")
