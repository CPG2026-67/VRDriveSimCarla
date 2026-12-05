"""
event_detector.py
Rule-based detection of driving events, no ML, plain thresholds.
Comparison-based rules (overspeeding) use the NPC reference; the rest
(lane departure, harsh braking, aggressive steering, collision) are
evaluated directly from the player's own telemetry / sensors.
"""

# Chosen defaults, not validated against a study. 3.9 m/s^2 is 0.4 g. Tune from
# the decel and lateral_accel columns of real session logs.
DEFAULT_THRESHOLDS = {
    "overspeed_margin_kmh": 10,   # player speed - npc avg speed
    "min_traffic_kmh": 15,        # slower traffic is queued or parked, not a reference
    "harsh_brake_mps2": 3.9,      # deceleration along the car
    "sharp_turn_mps2": 3.9,       # sideways acceleration
}


def is_speeding(
    player_telemetry: dict, npc_reference: dict, margin_kmh: float, min_traffic_kmh: float
) -> bool:
    """
    Compares the player with nearby traffic only, not the posted limit. So
    120 km/h in 120 km/h traffic passes, and nothing is flagged while the
    traffic around is slower than min_traffic_kmh, however fast the player is.
    """
    npc_speed = npc_reference.get("avg_speed")
    if npc_speed is None or npc_speed < min_traffic_kmh:
        return False
    return player_telemetry["speed"] - npc_speed > margin_kmh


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

    if is_speeding(
        player_telemetry, npc_reference, t["overspeed_margin_kmh"], t["min_traffic_kmh"]
    ):
        events.append("overspeeding")

    # Lane centers jump around inside junctions, so offsets there mean little.
    if not player_telemetry["in_junction"] and (
        abs(player_telemetry["lane_offset"]) > player_telemetry["lane_margin"]
    ):
        events.append("lane_departure")

    if player_telemetry["decel"] > t["harsh_brake_mps2"]:
        events.append("harsh_braking")

    if player_telemetry["lateral_accel"] > t["sharp_turn_mps2"]:
        events.append("aggressive_steering")

    return events
