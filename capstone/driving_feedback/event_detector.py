"""
event_detector.py
Rule-based detection of driving events — no ML, plain thresholds.
Comparison-based rules (overspeeding) use the NPC reference; the rest
(lane departure, harsh braking, aggressive steering, collision) are
evaluated directly from the player's own telemetry / sensors.
"""

DEFAULT_THRESHOLDS = {
    "overspeed_margin_kmh": 10,   # player speed - npc avg speed
    "lane_departure_m": 0.5,      # abs lane offset
    "harsh_brake": 0.8,           # brake pedal, 0-1
    "aggressive_steer": 0.7,      # steering, -1 to 1
}


def detect_events(player_telemetry, npc_reference, collision_flag=False,
                   thresholds=None):
    """
    Returns a list of event name strings. Can be empty, or contain more
    than one event on the same tick (e.g. harsh braking + lane departure
    at once).
    """
    t = thresholds or DEFAULT_THRESHOLDS
    events = []

    if collision_flag:
        events.append("collision")

    if npc_reference.get("avg_speed") is not None:
        margin = player_telemetry["speed"] - npc_reference["avg_speed"]
        if margin > t["overspeed_margin_kmh"]:
            events.append("overspeeding")

    if abs(player_telemetry["lane_offset"]) > t["lane_departure_m"]:
        events.append("lane_departure")

    if player_telemetry["brake"] > t["harsh_brake"]:
        events.append("harsh_braking")

    if abs(player_telemetry["steering"]) > t["aggressive_steer"]:
        events.append("aggressive_steering")

    return events
