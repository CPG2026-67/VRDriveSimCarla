"""
report.py
Builds the end-of-session driving report from the logged CSV data.
Can also be run standalone: python report.py session_log.csv 600
"""

import csv

from feedback import HOLD_S

# Ranked like a test marksheet: control faults are minor, a crash is serious.
# The values are chosen defaults, not taken from a licensing standard.
SCORE_PENALTIES = {
    "overspeeding": 5,
    "lane_departure": 3,
    "harsh_braking": 2,
    "aggressive_steering": 2,
    "collision": 25,
}
COLLISION_GAP_S = 3.0  # contact closer together than this is the same crash
MOVING_KMH = 1.0
MOVING_WINDOW_S = 1.0  # a head-on hit can stop the car before the row is logged


def count_events(rows) -> dict:
    """Counts faults in session log rows, which arrive about 10 times a second.

    An event counts once per unbroken run, and only if the run lasts HOLD_S, so
    whatever is too brief to be spoken is not scored either. A collision counts
    at once, unless the car had been standing still (someone else hit it) or it
    follows other contact within COLLISION_GAP_S.
    """
    counts = {event: 0 for event in SCORE_PENALTIES}
    since, counted = {}, set()
    last_contact = last_moving = float("-inf")
    for row in rows:
        now = float(row["timestamp"])
        current = {e.strip() for e in (row.get("events") or "").split("|")} & counts.keys()
        speed = row.get("player_speed")
        if speed in (None, "") or float(speed) >= MOVING_KMH:
            last_moving = now

        if "collision" in current:
            if now - last_contact >= COLLISION_GAP_S and now - last_moving <= MOVING_WINDOW_S:
                counts["collision"] += 1
            last_contact = now

        since = {e: since.get(e, now) for e in current - {"collision"}}
        counted &= current
        for event, started in since.items():
            # The tolerance covers float error in the logged timestamps.
            if event not in counted and now - started >= HOLD_S - 1e-6:
                counts[event] += 1
                counted.add(event)
    return counts


def rate_drive(score: int, counts: dict) -> str:
    """Turns the score and fault counts into the verdict printed on the report.

    Args:
        score: 0-100, penalties already taken off.
        counts: Faults per event name, e.g. counts["collision"].

    Returns:
        "Fail (collision)" for any drive with a crash, otherwise a score band.
    """
    if counts["collision"]:
        return "Fail (collision)"
    if score >= 90:
        return "Excellent"
    if score >= 75:
        return "Good"
    if score >= 50:
        return "Needs Improvement"
    return "Poor"


def build_report(log_path, duration_seconds):
    with open(log_path, newline="") as f:
        counts = count_events(csv.DictReader(f))

    score = 100
    for event, count in counts.items():
        score -= SCORE_PENALTIES[event] * count
    score = max(score, 0)
    rating = rate_drive(score, counts)

    minutes = int(duration_seconds // 60)
    seconds = int(duration_seconds % 60)

    report_lines = [
        "=" * 40,
        "DRIVING REPORT",
        "=" * 40,
        f"Duration: {minutes} min {seconds} sec",
        "",
        f"Overspeeding:         {counts['overspeeding']}",
        f"Lane departures:      {counts['lane_departure']}",
        f"Harsh braking:        {counts['harsh_braking']}",
        f"Aggressive steering:  {counts['aggressive_steering']}",
        f"Collisions:           {counts['collision']}",
        "",
        f"Final Score: {score}/100",
        f"Overall: {rating}",
        "=" * 40,
    ]
    report_text = "\n".join(report_lines)
    return report_text, score, counts


if __name__ == "__main__":
    import sys
    log_file = sys.argv[1] if len(sys.argv) > 1 else "session_log.csv"
    duration = float(sys.argv[2]) if len(sys.argv) > 2 else 0
    text, score, counts = build_report(log_file, duration)
    print(text)
