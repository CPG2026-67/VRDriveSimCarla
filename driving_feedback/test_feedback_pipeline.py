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
from feedback import FeedbackManager  # noqa: E402
from report import build_report  # noqa: E402
from run_session import get_or_spawn_hero  # noqa: E402


def score(event_rows: list) -> int:
    with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as f:
        f.write("timestamp,events\n")
        f.writelines(f"{i / 10},{events}\n" for i, events in enumerate(event_rows))
    try:
        return build_report(f.name, 60)[1]
    finally:
        os.unlink(f.name)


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


def test_report_counts_event_starts() -> None:
    demo = ["", "overspeeding", "lane_departure", "harsh_braking", "",
            "overspeeding|lane_departure|aggressive_steering"]
    assert score(demo) == 74
    assert score(["overspeeding"] * 20) == 95
    assert score(["overspeeding"] * 5 + [""] + ["overspeeding"] * 5) == 90
    # A second event starting must not recount the one already in progress.
    assert score(["overspeeding", "overspeeding|harsh_braking", "overspeeding"]) == 92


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


def test_speeding_rule_is_unchanged() -> None:
    def speeding(player: float, npc) -> bool:
        telemetry = {"speed": player, "lane_offset": 0, "brake": 0, "steering": 0}
        return "overspeeding" in detect_events(telemetry, {"avg_speed": npc})

    assert speeding(61, 50) and not speeding(60, 50) and not speeding(90, None)
    # Known gaps in the NPC-only rule.
    assert speeding(48, 0) and not speeding(120, 120)


def test_slow_speech_does_not_block() -> None:
    speaking, release = threading.Event(), threading.Event()
    threads = set()

    def init() -> mock.Mock:
        threads.add(threading.get_ident())
        return engine

    def run_and_wait() -> None:
        threads.add(threading.get_ident())
        speaking.set()
        release.wait(5)

    engine = mock.Mock()
    engine.runAndWait.side_effect = run_and_wait
    with mock.patch.dict(sys.modules, {"pyttsx3": mock.Mock(init=init)}):
        manager = FeedbackManager(use_popup=False)
        manager.handle_events(["overspeeding"])
        assert speaking.wait(2), "speech never started"

        start = time.time()
        manager.handle_events(["harsh_braking", "lane_departure", "collision"])
        assert time.time() - start < 0.1, "speech blocked the monitoring loop"
        assert manager._speech.qsize() == 1
        assert len(threads) == 1 and threading.get_ident() not in threads
        assert manager._on_cooldown("overspeeding")
        release.set()


def test_missing_speech_falls_back_to_text() -> None:
    with mock.patch.dict(sys.modules, {"pyttsx3": None}):
        manager = FeedbackManager(use_popup=False)
        deadline = time.time() + 2
        while manager.use_voice and time.time() < deadline:
            time.sleep(0.01)
        assert not manager.use_voice
        manager.handle_events(["collision"])


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print(f"ok  {name}")
