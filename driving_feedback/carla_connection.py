"""
carla_connection.py
Handles connecting to the CARLA simulator and accessing the world / player vehicle.
Does NOT modify NPC behavior, CARLA's Traffic Manager drives them as-is.
"""

import carla


def find_heroes(world: carla.World) -> list:
    """Return every vehicle tagged role_name=hero."""
    return [
        v for v in world.get_actors().filter("vehicle.*")
        if v.attributes.get("role_name") == "hero"
    ]


class CarlaConnection:
    def __init__(self, host="127.0.0.1", port=2000, timeout=10.0):
        self.host = host
        self.port = port
        self.client = carla.Client(host, port)
        self.client.set_timeout(timeout)
        self.world = None
        self.map = None
        self.player = None
        self.traffic_manager = None

    def connect(self):
        self.world = self.client.get_world()
        self.map = self.world.get_map()
        print(f"[CarlaConnection] Connected to CARLA at {self.host}:{self.port}")
        print(f"[CarlaConnection] Loaded map: {self.map.name}")
        return self.world

    def get_traffic_manager(self, tm_port=8000):
        self.traffic_manager = self.client.get_trafficmanager(tm_port)
        return self.traffic_manager

    def find_player_vehicle(self) -> carla.Vehicle:
        """
        Finds the hero, the same car the VR pawn attaches to. Never falls
        back to another vehicle, since that could score an NPC's driving.
        """
        heroes = find_heroes(self.world)
        if len(heroes) != 1:
            raise RuntimeError(
                f"Expected one vehicle with role_name=hero, found {len(heroes)}."
            )
        self.player = heroes[0]
        return self.player

    def get_all_vehicles(self):
        return list(self.world.get_actors().filter("vehicle.*"))

    def attach_collision_sensor(self, on_collision_callback):
        """
        Attaches a collision sensor to the player vehicle and invokes
        on_collision_callback(event) whenever a collision fires.
        """
        if self.player is None:
            raise RuntimeError("Player vehicle not set. Call find_player_vehicle() first.")

        blueprint_library = self.world.get_blueprint_library()
        collision_bp = blueprint_library.find("sensor.other.collision")
        collision_sensor = self.world.spawn_actor(
            collision_bp, carla.Transform(), attach_to=self.player
        )
        collision_sensor.listen(lambda event: on_collision_callback(event))
        return collision_sensor
