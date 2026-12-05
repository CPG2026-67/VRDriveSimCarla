"""
demo_offline.py

Standalone demo that proves the CORE LOGIC works without needing a live
CARLA connection. Uses fake/simulated telemetry instead of real sensor
data, so it can be run and shown to anyone, anywhere, with no simulator
running.

Run it with:
    python demo_offline.py
"""

import csv
from event_detector import detect_events
from report import build_report
from npc_comparison import DEFAULT_REFERENCE_SPEED_KMH, DEFAULT_REFERENCE_LANE_OFFSET_M


def print_header(title):
    print("\n" + "=" * 60)
    print(title)
    print("=" * 60)


def demo_event_detection():
    print_header("DEMO 1: Rule-based event detection")

    scenarios = [
        {
            "label": "Normal driving (should trigger nothing)",
            "player": {"speed": 48, "lane_offset": 0.05},
            "npc": {"npc_count": 3, "avg_speed": 47, "avg_lane_offset": 0.03},
            "collision": False,
        },
        {
            "label": "Driving much faster than nearby traffic",
            "player": {"speed": 68, "lane_offset": 0.1},
            "npc": {"npc_count": 4, "avg_speed": 50, "avg_lane_offset": 0.05},
            "collision": False,
        },
        {
            "label": "Drifting out of the lane",
            "player": {"speed": 50, "lane_offset": 1.1},
            "npc": {"npc_count": 2, "avg_speed": 49, "avg_lane_offset": 0.02},
            "collision": False,
        },
        {
            "label": "Slamming the brakes and jerking the wheel at once",
            "player": {"speed": 40, "lane_offset": 0.15, "decel": 6.5, "lateral_accel": 4.5},
            "npc": {"npc_count": 3, "avg_speed": 45, "avg_lane_offset": 0.05},
            "collision": False,
        },
        {
            "label": "Collision detected",
            "player": {"speed": 30, "lane_offset": 0.1},
            "npc": {"npc_count": 2, "avg_speed": 40, "avg_lane_offset": 0.02},
            "collision": True,
        },
        {
            "label": "Empty road, no NPCs anywhere -- falls back to default "
                      "reference speed instead of skipping the check",
            "player": {"speed": 75, "lane_offset": 0.1},
            "npc": {"npc_count": 0, "avg_speed": DEFAULT_REFERENCE_SPEED_KMH,
                    "avg_lane_offset": DEFAULT_REFERENCE_LANE_OFFSET_M,
                    "radius_used": None, "used_default": True},
            "collision": False,
        },
    ]

    # Readings every scenario shares unless it overrides them.
    cruising = {"decel": 0.0, "lateral_accel": 0.0, "lane_margin": 0.8, "in_junction": False}

    for i, scenario in enumerate(scenarios, start=1):
        scenario["player"] = {**cruising, **scenario["player"]}
        events = detect_events(
            scenario["player"], scenario["npc"], collision_flag=scenario["collision"]
        )
        print(f"\nScenario {i}: {scenario['label']}")
        print(f"  Player telemetry : {scenario['player']}")
        print(f"  Nearby NPC avg   : speed={scenario['npc']['avg_speed']} km/h, "
              f"lane_offset={scenario['npc']['avg_lane_offset']} m")
        if events:
            print(f"  --> EVENTS DETECTED: {', '.join(e.upper() for e in events)}")
        else:
            print(f"  --> No events detected (clean driving)")


def demo_report_generation():
    print_header("DEMO 2: End-of-session report generation")

    fake_log_path = "demo_session_log.csv"
    fake_rows = [
        {"timestamp": 0.1, "player_speed": 48, "npc_avg_speed": 49, "lane_offset": 0.05,
         "steering": 0.0, "brake": 0.0, "throttle": 0.5, "events": ""},
        {"timestamp": 0.2, "player_speed": 67, "npc_avg_speed": 50, "lane_offset": 0.10,
         "steering": 0.1, "brake": 0.0, "throttle": 0.6, "events": "overspeeding"},
        {"timestamp": 0.3, "player_speed": 55, "npc_avg_speed": 51, "lane_offset": 0.72,
         "steering": 0.2, "brake": 0.0, "throttle": 0.4, "events": "lane_departure"},
        {"timestamp": 0.4, "player_speed": 43, "npc_avg_speed": 47, "lane_offset": 0.10,
         "steering": 0.0, "brake": 0.9, "throttle": 0.0, "events": "harsh_braking"},
        {"timestamp": 0.5, "player_speed": 42, "npc_avg_speed": 44, "lane_offset": 0.12,
         "steering": 0.0, "brake": 0.0, "throttle": 0.2, "events": ""},
        {"timestamp": 0.6, "player_speed": 60, "npc_avg_speed": 42, "lane_offset": 0.85,
         "steering": 0.85, "brake": 0.0, "throttle": 0.5,
         "events": "overspeeding|lane_departure|aggressive_steering"},
    ]

    with open(fake_log_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fake_rows[0].keys())
        writer.writeheader()
        writer.writerows(fake_rows)

    print(f"\nBuilt a fake {len(fake_rows)}-row session log: {fake_log_path}")
    print("(This stands in for the CSV that main.py would produce from a real drive.)")

    report_text, score, counts = build_report(fake_log_path, duration_seconds=45)
    print("\nGenerated report:\n")
    print(report_text)


if __name__ == "__main__":
    demo_event_detection()
    demo_report_generation()
    print("\nDone. No CARLA connection was needed for this demo -- only")
    print("event_detector.py and report.py, which contain the core logic.")
