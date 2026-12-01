"""
telemetry.py
Reads raw telemetry from a vehicle actor: speed, steering, throttle, brake,
position, and lane offset. Used for both the player and NPCs.
"""

import math


def get_speed_kmh(vehicle):
    velocity = vehicle.get_velocity()
    speed_ms = math.sqrt(velocity.x ** 2 + velocity.y ** 2 + velocity.z ** 2)
    return speed_ms * 3.6


def get_control_state(vehicle):
    control = vehicle.get_control()
    return {
        "steering": control.steer,
        "throttle": control.throttle,
        "brake": control.brake,
    }


def get_position(vehicle):
    loc = vehicle.get_location()
    return {"x": loc.x, "y": loc.y, "z": loc.z}


def get_lane_offset(vehicle, carla_map):
    """
    Signed distance (meters) of the vehicle from the center of its current
    lane, using the lane waypoint's right vector to determine sign
    (positive = right of center, negative = left of center).
    """
    vehicle_loc = vehicle.get_location()
    waypoint = carla_map.get_waypoint(vehicle_loc, project_to_road=True)
    lane_center = waypoint.transform.location

    dx = vehicle_loc.x - lane_center.x
    dy = vehicle_loc.y - lane_center.y

    right_vector = waypoint.transform.get_right_vector()
    signed_offset = dx * right_vector.x + dy * right_vector.y
    return signed_offset


def get_player_telemetry(vehicle, carla_map):
    """
    Returns a single dict with everything the rule engine and logger need.
    """
    control = get_control_state(vehicle)
    return {
        "speed": get_speed_kmh(vehicle),
        "steering": control["steering"],
        "throttle": control["throttle"],
        "brake": control["brake"],
        "position": get_position(vehicle),
        "lane_offset": get_lane_offset(vehicle, carla_map),
    }
