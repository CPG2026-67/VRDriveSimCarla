"""
report.py
Builds the end-of-session driving report from the logged CSV data.
Can also be run standalone: python report.py session_log.csv 600
"""

import csv

SCORE_PENALTIES = {
    "overspeeding": 5,
    "lane_departure": 5,
    "harsh_braking": 3,
    "aggressive_steering": 3,
    "collision": 20,
}


def build_report(log_path, duration_seconds):
    counts = {event: 0 for event in SCORE_PENALTIES}
    previous = set()

    with open(log_path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Rows are logged about 10 times a second, so count an event when
            # it starts, not on every row it lasts.
            current = {e.strip() for e in (row.get("events") or "").split("|")}
            for event in current - previous:
                if event in counts:
                    counts[event] += 1
            previous = current

    score = 100
    for event, count in counts.items():
        score -= SCORE_PENALTIES[event] * count
    score = max(score, 0)

    if score >= 90:
        rating = "Excellent"
    elif score >= 75:
        rating = "Good"
    elif score >= 50:
        rating = "Needs Improvement"
    else:
        rating = "Poor"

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
