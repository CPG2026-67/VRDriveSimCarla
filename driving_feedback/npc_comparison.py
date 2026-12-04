"""
npc_comparison.py
Finds NPC vehicles near the player and computes reference values
(average speed, average lane offset) for the rule engine to compare against.

Search widens automatically if nothing is found nearby (30m -> 60m -> 100m).
If NO NPCs are found at any radius (a genuinely empty road), this falls
back to pre-decided default values instead of returning "no data" --
so the overspeeding/lane checks still have something to compare against
even when you're driving alone.
"""

import math
from telemetry import get_speed_kmh, get_lane_offset

# Radii (meters) tried in order. Primary radius first, then progressively
# wider fallbacks if no NPCs are found nearby.
FALLBACK_RADII = [30.0, 60.0, 100.0]

# Used ONLY when no NPCs are found at any radius above (empty road).
# Treat this as "assume traffic is moving at a normal urban pace."
DEFAULT_REFERENCE_SPEED_KMH = 50.0
DEFAULT_REFERENCE_LANE_OFFSET_M = 0.0


def get_nearby_npcs(player, all_vehicles, radius=30.0):
    """
    Returns the subset of all_vehicles (excluding the player) within
    `radius` meters of the player.
    """
    player_loc = player.get_location()
    nearby = []

    for vehicle in all_vehicles:
        if vehicle.id == player.id:
            continue
        loc = vehicle.get_location()
        distance = math.sqrt(
            (loc.x - player_loc.x) ** 2 +
            (loc.y - player_loc.y) ** 2 +
            (loc.z - player_loc.z) ** 2
        )
        if distance <= radius:
            nearby.append(vehicle)

    return nearby


def get_npc_reference(player, all_vehicles, carla_map, radius=None,
                       fallback_radii=None):
    """
    Computes average NPC speed and average NPC lane offset among nearby
    NPCs.

    Search widens automatically: tries `radius` (or FALLBACK_RADII if
    radius is None) in order, using the first radius that finds any NPCs.

    If NOTHING is found even at the widest radius, returns pre-decided
    default reference values (DEFAULT_REFERENCE_SPEED_KMH /
    DEFAULT_REFERENCE_LANE_OFFSET_M) instead of None, so comparison-based
    rules like overspeeding keep working on an empty road. "used_default"
    tells the caller whether real NPC data or the fallback was used.
    """
    radii_to_try = fallback_radii or FALLBACK_RADII
    if radius is not None and radius not in radii_to_try:
        radii_to_try = [radius] + [r for r in radii_to_try if r > radius]

    for r in radii_to_try:
        nearby = get_nearby_npcs(player, all_vehicles, radius=r)
        if nearby:
            speeds = [get_speed_kmh(v) for v in nearby]
            lane_offsets = [get_lane_offset(v, carla_map) for v in nearby]
            return {
                "npc_count": len(nearby),
                "avg_speed": sum(speeds) / len(speeds),
                "avg_lane_offset": sum(lane_offsets) / len(lane_offsets),
                "radius_used": r,
                "used_default": False,
            }

    # No NPCs found even at the widest fallback radius -- genuinely empty
    # road. Fall back to pre-decided defaults so the rule engine still has
    # something to compare against.
    return {
        "npc_count": 0,
        "avg_speed": DEFAULT_REFERENCE_SPEED_KMH,
        "avg_lane_offset": DEFAULT_REFERENCE_LANE_OFFSET_M,
        "radius_used": None,
        "used_default": True,
    }
