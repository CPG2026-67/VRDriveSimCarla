"""
main.py
Ties everything together:

CARLA -> telemetry -> NPC comparison -> rule engine -> feedback -> logging -> report

Run modes:
  python main.py --print-only          # Milestone 1: just print telemetry + events
  python main.py                       # Full run: popup + voice + logging + report
  python main.py --duration 300        # 5-minute session
  python main.py --no-voice            # Popups only, no speech
  python main.py --no-gui              # No subtitle window, e.g. without a display
"""

import csv
import threading
import time
import argparse
from typing import List, Optional

from carla_connection import CarlaConnection
from telemetry import get_player_telemetry
from npc_comparison import get_npc_reference
from event_detector import detect_events
from feedback import FeedbackManager, Subtitles
from report import build_report

TICK_INTERVAL = 0.1  # seconds (100 ms)
LOG_PATH = "session_log.csv"
# npc_comparison.py now widens the search itself (30m -> 60m -> 100m) and
# falls back to pre-decided default values if the road is empty, so we no
# longer need to pass a single fixed NPC_RADIUS here.


def main(
    argv: Optional[List[str]] = None,
    subtitles: Optional[Subtitles] = None,
    stop: Optional[threading.Event] = None,
) -> None:
    """Runs one feedback session.

    Args:
        argv: Command line arguments, sys.argv when None.
        subtitles: Where to show spoken lines instead of a window of their own.
        stop: Ends the session early when set, e.g. when the driver window closes.
    """
    parser = argparse.ArgumentParser(description="CARLA driving-behavior feedback system")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=2000)
    parser.add_argument("--duration", type=float, default=600,
                         help="Session length in seconds (default 10 min)")
    parser.add_argument("--no-voice", action="store_true")
    parser.add_argument("--no-gui", action="store_true", help="No subtitle window")
    parser.add_argument("--print-only", action="store_true",
                         help="Milestone-1 mode: just print telemetry, skip popup/voice/logging")
    args = parser.parse_args(argv)

    connection = CarlaConnection(host=args.host, port=args.port)
    world = connection.connect()
    carla_map = world.get_map()
    player = connection.find_player_vehicle()

    collision_flags = {"hit": False}

    def on_collision(event):
        collision_flags["hit"] = True

    collision_sensor = None
    feedback = None
    log_file = None
    writer = None

    if not args.print_only:
        feedback = FeedbackManager(
            use_voice=not args.no_voice, use_gui=not args.no_gui, subtitles=subtitles
        )
        log_file = open(LOG_PATH, "w", newline="")
        writer = csv.DictWriter(log_file, fieldnames=[
            "timestamp", "player_speed", "npc_avg_speed",
            "lane_offset", "steering", "brake", "throttle", "decel", "lateral_accel", "events",
        ])
        writer.writeheader()
        collision_sensor = connection.attach_collision_sensor(on_collision)

    start_time = time.time()
    print("[main] Starting session. Ctrl+C to stop early.")

    try:
        while time.time() - start_time < args.duration and not (stop and stop.is_set()):
            tick_start = time.time()

            all_vehicles = connection.get_all_vehicles()
            player_telemetry = get_player_telemetry(player, carla_map)
            npc_reference = get_npc_reference(player, all_vehicles, carla_map)

            if args.print_only:
                npc_speed_str = (
                    f"{npc_reference['avg_speed']:.1f} km/h"
                    if npc_reference["avg_speed"] is not None else "N/A"
                )
                print(
                    f"PLAYER SPEED: {player_telemetry['speed']:.1f} km/h | "
                    f"NPC AVG SPEED: {npc_speed_str} | "
                    f"LANE OFFSET: {player_telemetry['lane_offset']:.2f} m"
                )
                events = detect_events(player_telemetry, npc_reference)
                if events:
                    print(f"   EVENT: {', '.join(e.upper() for e in events)}")

            else:
                events = detect_events(
                    player_telemetry, npc_reference,
                    collision_flag=collision_flags["hit"],
                )
                collision_flags["hit"] = False

                feedback.handle_events(events, player_telemetry)

                writer.writerow({
                    "timestamp": round(time.time() - start_time, 2),
                    "player_speed": round(player_telemetry["speed"], 2),
                    "npc_avg_speed": (
                        round(npc_reference["avg_speed"], 2)
                        if npc_reference["avg_speed"] is not None else ""
                    ),
                    "lane_offset": round(player_telemetry["lane_offset"], 3),
                    "steering": round(player_telemetry["steering"], 3),
                    "brake": round(player_telemetry["brake"], 3),
                    "throttle": round(player_telemetry["throttle"], 3),
                    "decel": round(player_telemetry["decel"], 2),
                    "lateral_accel": round(player_telemetry["lateral_accel"], 2),
                    "events": "|".join(events),
                })

            elapsed = time.time() - tick_start
            sleep_time = TICK_INTERVAL - elapsed
            if sleep_time > 0:
                time.sleep(sleep_time)

    except KeyboardInterrupt:
        print("\n[main] Session stopped by user.")

    finally:
        if log_file:
            log_file.close()
        if collision_sensor is not None and collision_sensor.is_alive:
            collision_sensor.stop()
            collision_sensor.destroy()

    if not args.print_only:
        duration = time.time() - start_time
        report_text, score, counts = build_report(LOG_PATH, duration)
        print("\n" + report_text)
        with open("driving_report.txt", "w") as f:
            f.write(report_text)


if __name__ == "__main__":
    main()
