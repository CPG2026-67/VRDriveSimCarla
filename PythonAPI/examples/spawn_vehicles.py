"""
spawn_vehicles.py — Spawn NPC vehicles only. Skips hero vehicle.
Usage: python spawn_vehicles.py -n 30
Press Ctrl+C to destroy vehicles and exit.
"""
import carla
import random
import time
import argparse

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('-n', type=int, default=30, help='Number of vehicles')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=2000)
    args = parser.parse_args()

    spawned_vehicles = []

    client = carla.Client(args.host, args.port)
    client.set_timeout(10.0)

    try:
        world = client.get_world()
        traffic_manager = client.get_trafficmanager()
        traffic_manager.set_synchronous_mode(False)

        bp_lib = world.get_blueprint_library()
        vehicle_bps = bp_lib.filter('vehicle.*')
        print(f"Found {len(vehicle_bps)} vehicle blueprints")

        if not vehicle_bps:
            print("ERROR: No vehicle blueprints found!")
            return

        spawn_points = world.get_map().get_spawn_points()
        random.shuffle(spawn_points)
        print(f"Found {len(spawn_points)} spawn points")

        # Find existing hero vehicle so we don't spawn on top of it
        existing_vehicles = world.get_actors().filter('vehicle.*')
        hero_id = None
        for v in existing_vehicles:
            if v.attributes.get('role_name') == 'hero':
                hero_id = v.id
                print(f"Found hero vehicle: {v.type_id} (id={v.id}) — will not touch it")
                break

        count = min(args.n, len(spawn_points))

        for i in range(count):
            bp = random.choice(vehicle_bps)
            if bp.has_attribute('color'):
                color = random.choice(bp.get_attribute('color').recommended_values)
                bp.set_attribute('color', color)
            bp.set_attribute('role_name', 'autopilot')

            vehicle = world.try_spawn_actor(bp, spawn_points[i])
            if vehicle:
                vehicle.set_autopilot(True, traffic_manager.get_port())
                spawned_vehicles.append(vehicle)

        print(f"\nSpawned {len(spawned_vehicles)} NPC vehicles with autopilot")
        print("Press Ctrl+C to destroy them and exit\n")

        while True:
            time.sleep(1.0)

    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        # Only destroy vehicles WE spawned, never the hero
        if spawned_vehicles:
            print(f"Destroying {len(spawned_vehicles)} NPC vehicles...")
            client.apply_batch([carla.command.DestroyActor(v) for v in spawned_vehicles])
        print("Done")

if __name__ == '__main__':
    main()