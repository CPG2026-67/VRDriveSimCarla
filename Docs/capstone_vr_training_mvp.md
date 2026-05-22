# Capstone VR Driving MVP

This is the reduced-scope version of the project for now:

- spawn one vehicle
- attach a camera to the vehicle for a cockpit-style view
- control the vehicle with normal WASD keys

## Implemented Entry Point

- Script: `PythonAPI/examples/vr_drive_wasd.py`

## What It Does

1. Spawns a hero vehicle in CARLA.
2. Attaches an RGB camera directly to the vehicle.
3. Renders the camera feed in a pygame window.
4. Drives the vehicle with:
   - `W` throttle
   - `S` brake
   - `A/D` steer
   - `Space` hand brake
   - `Esc` quit

## Run

From repo root:

```bash
.\.venv\Scripts\python.exe PythonAPI/examples/vr_drive_wasd.py --sync
```

If you want the standard asynchronous mode, remove `--sync`.

## Notes

- The camera is attached to the vehicle, so it behaves like a fixed in-car / VR-style viewpoint.
- This keeps the implementation small while you wait for the hardware and headset-side work.
- Use the recreated workspace `.venv` with Python 3.11 for this demo on Windows.
