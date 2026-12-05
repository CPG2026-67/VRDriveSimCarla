"""
run_session.py
Runs one driving session: hero car, NPC traffic, then live feedback and a report.

The hero is spawned through the CARLA API, so Python can see it and the VR pawn
can find it by its role_name:hero tag. This script never drives the hero. The VR
pawn (or manual_control.py on a stock server) does that.

Usage: python run_session.py -n 15 --duration 300
"""

import argparse
import signal
import subprocess
import sys
import threading
from pathlib import Path
from typing import List, Optional, Tuple

import carla

from carla_connection import find_heroes
from feedback import Subtitles
from main import main as run_feedback

SPAWN_NPCS = Path(__file__).resolve().parents[1] / "PythonAPI/examples/spawn_vehicles.py"


def get_or_spawn_hero(world: carla.World, model: str) -> Tuple[carla.Vehicle, bool]:
    """Return the hero and whether this call created it."""
    heroes = find_heroes(world)
    if len(heroes) > 1:
        raise RuntimeError(
            f"Found {len(heroes)} vehicles with role_name=hero, expected at most one."
        )
    if heroes:
        return heroes[0], False

    blueprints = world.get_blueprint_library().filter(model)
    if len(blueprints) == 0:
        raise RuntimeError(f"No vehicle matches '{model}'.")
    blueprint = blueprints[0]
    blueprint.set_attribute("role_name", "hero")

    for spawn_point in world.get_map().get_spawn_points():
        hero = world.try_spawn_actor(blueprint, spawn_point)
        if hero is not None:
            return hero, True
    raise RuntimeError("No free spawn point for the hero.")


def wait_until_visible(world: carla.World, hero: carla.Vehicle) -> None:
    """Wait for the hero to reach the world snapshot, or its state reads as zeros."""
    for _ in range(100):
        if world.wait_for_tick(10.0).find(hero.id) is not None:
            return
    raise RuntimeError("The hero never appeared in the world snapshot.")


def start_traffic(args: argparse.Namespace) -> subprocess.Popen:
    """Start the NPC spawner in its own session, so Ctrl+C does not reach it twice."""
    traffic = subprocess.Popen(
        [sys.executable, str(SPAWN_NPCS), "-n", str(args.vehicles),
         "--host", args.host, "--port", str(args.port)],
        start_new_session=True,
    )
    try:
        code = traffic.wait(timeout=3)
    except subprocess.TimeoutExpired:
        return traffic
    raise RuntimeError(f"NPC spawner exited during startup with code {code}.")


def stop_traffic(traffic: subprocess.Popen) -> None:
    """Ask the spawner to remove its own NPCs. Killing it would leave them behind."""
    if traffic.poll() is not None:
        print("[session] NPC spawner had already stopped. Check for leftover NPCs.")
        return
    traffic.send_signal(signal.SIGINT)
    try:
        traffic.wait(timeout=30)
    except subprocess.TimeoutExpired:
        print(f"[session] NPC spawner (pid {traffic.pid}) is still cleaning up, not killing it.")


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run one combined driving session")
    parser.add_argument("-n", "--vehicles", type=int, default=15, help="Number of NPC vehicles")
    parser.add_argument("--vehicle", default="vehicle.lincoln.mkz*",
                        help="Hero model. For VR, match the car BP_User's SeatOffset was set for")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=2000)
    parser.add_argument("--duration", type=float, default=600, help="Session length in seconds")
    parser.add_argument("--no-voice", action="store_true")
    parser.add_argument("--no-gui", action="store_true", help="No subtitle window")
    parser.add_argument("--print-only", action="store_true")
    return parser.parse_args(argv)


def run(
    args: argparse.Namespace,
    subtitles: Optional[Subtitles] = None,
    stop: Optional[threading.Event] = None,
) -> None:
    """Runs the session. subtitles and stop are passed on to main.main."""

    feedback_args = [
        "--host", args.host, "--port", str(args.port), "--duration", str(args.duration),
    ]
    if args.no_voice:
        feedback_args.append("--no-voice")
    if args.no_gui:
        feedback_args.append("--no-gui")
    if args.print_only:
        feedback_args.append("--print-only")

    client = carla.Client(args.host, args.port)
    client.set_timeout(10.0)
    world = client.get_world()

    hero, created = get_or_spawn_hero(world, args.vehicle)
    traffic = None
    try:
        print(f"[session] {'Spawned' if created else 'Using existing'} hero "
              f"id={hero.id} model={hero.type_id}")
        wait_until_visible(world, hero)
        traffic = start_traffic(args)
        run_feedback(feedback_args, subtitles, stop)
    except KeyboardInterrupt:
        print("\n[session] Stopped during startup.")
    finally:
        try:
            if traffic is not None:
                stop_traffic(traffic)
        finally:
            if created and hero.is_alive:
                hero.destroy()


def main() -> None:
    run(parse_args())


if __name__ == "__main__":
    main()
