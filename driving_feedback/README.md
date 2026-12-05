# CARLA Driving-Behavior Feedback System

Krish Rally's `Carla_Driving` prototype (imported at `74b82ab14`), now connected
to the VR pawn's hero car. Run the combined session from the repo root with
`pixi run stock-session`, or `pixi run session` for the source build.

On stock CARLA, `stock-session` runs `drive.py`: one window where you drive the
hero with manual_control's keys (WASD, Esc to quit), with the feedback drawn as
subtitles on top. The window can be resized or maximised, and F11 toggles full
screen.
After the size holds for 0.3 s the camera is respawned at that size, so the
picture is rendered at the window's resolution instead of stretched.

A rule-based (no ML) system that compares the player's driving to nearby
NPC traffic in CARLA and gives real-time popup + voice feedback, then a
final driving report.

```
CARLA
  │
  ├── PLAYER CAR
  └── NPC CARS (driven by CARLA Traffic Manager, untouched)
        │
        ▼
  Read vehicle telemetry
        │
        ▼
  Compare player vs. nearby NPCs
        │
        ▼
  Rule engine (thresholds, no ML)
        │
        ▼
  Popup + voice feedback
        │
        ▼
  Log session data → Final driving report
```

## Files

| File                 | Responsibility                                             |
|----------------------|--------------------------------------------------------------|
| `carla_connection.py`| Connect to CARLA, find the player vehicle, attach sensors    |
| `telemetry.py`       | Read controls, speed, accelerations, lane offset and margin  |
| `npc_comparison.py`  | Find nearby NPCs, compute their average speed/lane offset    |
| `event_detector.py`  | Threshold-based rules → list of event names                  |
| `feedback.py`        | Popup text, subtitle window, offline neural voice (Piper)    |
| `report.py`          | Builds the end-of-session score + report from the CSV log    |
| `main.py`            | Wires the whole pipeline together, runs the tick loop        |
| `run_session.py`     | Hero, NPC traffic, feedback and cleanup in one command       |
| `drive.py`           | Stock CARLA: drive and see feedback in one resizable window  |
| `test_feedback_pipeline.py` | Offline checks, run with `pixi run test`              |

## Setup

1. Have a CARLA server running (`CarlaUE4.exe` / `./CarlaUE4.sh`) with a
   player vehicle already spawned and tagged `role_name=hero`. There must
   be exactly one. `run_session.py` can spawn it and the NPCs for you.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
   Note: the `carla` PyPI package version must match your CARLA server
   version. If `pip install carla` doesn't work for your version, use
   the `.whl` file shipped inside your CARLA installation's `PythonAPI`
   folder instead (`pip install <path-to-carla-whl>`).
3. Download the voice model (about 60 MB, kept out of Git in `voices/`):
   ```bash
   pixi run voice
   ```
   Without pixi: `python -m piper.download_voices --data-dir voices en_GB-alba-medium`
   from this folder. If the voice can't start, the session prints `VOICE OFF`
   with the reason and carries on with text.

## Recommended build order

**1. Milestone 1: just prove telemetry + comparison works:**
```bash
python main.py --print-only
```
This should print something like:
```
PLAYER SPEED: 62.0 km/h | NPC AVG SPEED: 49.2 km/h | LANE OFFSET: 0.62 m
   EVENT: OVERSPEEDING
```

**2. Full run: popup + voice + logging + report:**
```bash
python main.py --duration 300
```
This runs for 5 minutes, prints popups and speaks feedback (via
Piper) on rule violations, logs every tick to `session_log.csv`, and
writes `driving_report.txt` with the final score at the end.

Useful flags:
- `--no-voice`: popups only, no speech
- `--no-gui`: no subtitle window, e.g. over SSH
- `--host` / `--port`: if CARLA isn't on `127.0.0.1:2000`
- `--duration <seconds>`: session length

## Tuning the rules

Thresholds live in `event_detector.py` (`DEFAULT_THRESHOLDS`):

```python
DEFAULT_THRESHOLDS = {
    "overspeed_margin_kmh": 10,
    "min_traffic_kmh": 15,
    "harsh_brake_mps2": 3.9,
    "sharp_turn_mps2": 3.9,
}
```

| Fault | Fires when | Penalty |
|---|---|---|
| Overspeeding | More than 10 km/h above nearby traffic that is itself doing 15 km/h or more | 5 |
| Lane departure | A side of the car reaches the lane line, outside junctions | 3 |
| Harsh braking | Deceleration above 3.9 m/s² (0.4 g) | 2 |
| Aggressive steering | Sideways acceleration above 3.9 m/s² (0.4 g) | 2 |
| Collision | Contact while the car is, or was just, moving | 25 |

Braking and steering are judged from the car's motion, not pedal or wheel
position, so a keyboard and a pedal set are treated alike. Thresholds and
penalties are chosen defaults, not validated against a study or a licensing
standard. Tune them from the `decel` and `lateral_accel` columns of
`session_log.csv`.

Penalties live in `report.py` (`SCORE_PENALTIES`), starting from 100. A fault
counts once per unbroken run, and only if it lasts 0.5 s, the same hold the
voice uses. Contact within 3 s of earlier contact is the same crash.

Known gaps: a deliberate lane change counts as a departure, the posted speed
limit is ignored, and there is no red-light rule.

`run_session.py` has only been tested on Linux. Stopping traffic needs a
different signal on Windows.

## Voice and subtitles

Speech plays on the PC, not in the headset. Every spoken line is also shown
as a subtitle. With `drive.py` it is drawn over the driving view, sized to the
window. `run_session.py` on its own (the VR path, where Unreal draws the view)
opens a small subtitle window (pygame) instead, with the last four lines and
their times.

The voice is [Piper](https://github.com/OHF-Voice/piper1-gpl), a small neural
model that runs offline on the CPU. We first used pyttsx3 with espeak-ng, which
sounded robotic because espeak builds speech from rules, not recordings. Piper
synthesizes a line in about a twentieth of its length, and each distinct line
is cached, so there is no noticeable delay. The voice `en_GB-alba-medium` was
picked by ear over `en_US-lessac` and `en_US-libritts_r`. Licenses: piper-tts
is GPL-3.0, and the alba voice was trained on a CC BY 4.0 dataset.

Each warning has two or three phrasings, picked at random and never the same
one twice in a row, so repeated advice doesn't sound canned.

The detector fires up to five events ten times a second, so the voice is
paced. The constants are at the top of `feedback.py`:

| Constant | Default | Why |
|---|---|---|
| `GAP_S` | 3 s | Silence after each line, so the driver can act on it before hearing the next one |
| `REPEAT_S` | 15 s | The same advice isn't repeated sooner, so a held condition doesn't nag |
| `HOLD_S` | 0.5 s | A condition must last 5 ticks, so a value flickering over a threshold isn't spoken |

When several events are active, the most serious is spoken: collision, lane
departure, speeding, steering, braking. A collision skips the gap and waits
for the current line at most. Nothing else waits, so nothing is spoken late.
These are starting values picked by hand, not tuned in a study. The CSV log
and report still count every event, whatever was spoken.

## Deliberately left out

No ML model, no training dataset, no computer vision, no custom NPC AI.
CARLA's Traffic Manager already drives the NPCs, and all event detection
is threshold-based. If a generative component is required later, the
cleanest place to add one is inside `feedback.py`: keep event *detection*
rule-based, and only use an LLM to turn an already-detected event +
context into a more natural coaching sentence.
