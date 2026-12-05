# Status

Related: [`architecture.md`](architecture.md) for the target design.
[`design-rationale.md`](design-rationale.md) for why each piece is designed
this way.

## Canonical deliverables (from the submitted proposal, `proposal.pdf`)

1. Functional VR driving simulator with CARLA streamed to Meta Quest 3 across
   2 driving scenarios (urban navigation and adverse weather).
2. Integrated hardware control system supporting 3 physical input devices
   (steering wheel, pedals, shifter) with calibrated mapping.
3. AI instructor module delivering voice guidance covering 4 instruction
   types (speed, lane position, hazard response, maneuver feedback), plus
   automated post-session reports with 5 performance metrics.
4. Adaptive training with 2 difficulty levels (beginner, advanced).
5. Validated complete system demonstrated through 4 documented test
   sessions, including 1 full 5-minute demonstration video and comprehensive
   technical documentation (architecture, setup guide, API reference).

These numbers are what was formally submitted and are what the project is
accountable to.

### Internal stretch goals (non-binding)

An earlier planning note (`capstone-info/DELIVERABLES.md`, outside this
repo) sketched more ambitious targets: 8 test sessions, a highway-merging
scenario instead of or in addition to adverse weather, 60+ FPS sustained,
120ms or less motion-to-photon latency, 15ms or less input response. These
are not the submitted commitment. Treat them as aspirational internal
targets only, and never cite them to an evaluator as a promised deliverable.

## Execution plan (8 phases)

1. Requirement analysis and system design
2. Hardware integration (wheel, pedals, shifter)
3. Simulation integration (CARLA)
4. VR integration (Unreal Engine)
5. AI instructor development (LLM integration)
6. System integration (connect all modules)
7. Testing and evaluation
8. Final deployment and documentation

Current position: phases 3 to 5 are partly done. Traffic and rule-based
feedback work together on stock CARLA 0.9.15. The VR pawn has been changed to
use the same hero car, but that change hasn't been compiled. Hardware (phase 2)
and the LLM part of phase 5 haven't started.

## Implemented vs. pending

| Area | Status | Where |
|---|---|---|
| NPC traffic spawner (autopilot vehicles, hero-safe) | Done | `PythonAPI/examples/spawn_vehicles.py` |
| VR pawn (HMD camera, Enhanced Input actions, attaches to the `role_name:hero` car, even if it spawns late) | Written, but the hero changes haven't been compiled or run | `Unreal/CarlaUnreal/Source/CarlaUnreal/VRDrivePawn.{h,cpp}` |
| DriveSim game mode (default pawn points to `BP_User` Blueprint) | C++ written. `BP_User`, `BP_CarlaGameMode` and the input assets are missing | `Unreal/CarlaUnreal/Source/CarlaUnreal/DriveSim/DriveSimGameMode.{h,cpp}` |
| Windows launch tooling | Done | `Util/Launch-Carla.cmd`, `Util/Track-UnrealLaunchLogs.ps1` |
| WASD cockpit-cam driving demo | Documented but not committed: `Docs/capstone_vr_training_mvp.md` describes `PythonAPI/examples/vr_drive_wasd.py`, which does not exist in this repo yet | n/a |
| Physical hardware input service (wheel/pedals/shifter calibration) | Not started | n/a |
| Telemetry stream (ZMQ/WebSocket) | Not started | n/a |
| Combined session (one hero, NPC traffic, feedback, cleanup) | Tested on stock CARLA 0.9.15 with scripted driving. Not tested on our 0.10 build or in VR | `driving_feedback/run_session.py` |
| Event detection / rule engine | Five rules: NPC-relative speeding (off when traffic is under 15 km/h), lane departure (side of the car over the line, off in junctions), harsh braking and sharp turning (0.4 g of real acceleration) and collision. Thresholds are chosen defaults. Tested offline only; the current thresholds have not had a live drive. No red-light rule, and speeding ignores the posted limit | `driving_feedback/event_detector.py` |
| LLM instructor plus voice output | No LLM. Fixed lines with two or three phrasings each, spoken by an offline neural voice (Piper), paced to one line at a time with a 3 s gap, and shown as subtitles on the PC: over the driving view on stock CARLA, in a separate window on the VR path. Plays on the PC, not in the headset. Pacing is tested offline with a fake engine and clock; the real voice was tested on Linux, not on Windows | `driving_feedback/feedback.py` |
| Quest 3 VR streaming (vs. desktop preview) | Not started | n/a |
| Adaptive difficulty | Not started | n/a |
| Data logging / post-session reports | CSV log, score and five event counts work. A fault counts once if held 0.5 s, and one crash counts once. Penalty weights are chosen defaults, not validated. Not yet compared with the five promised metrics | `driving_feedback/report.py` |

Synchronous mode isn't turned on by the combined session, so don't claim
deterministic sessions. The main integration test is still to build the pawn,
press Play, start a session, and check that Unreal's `[INPUT]` values match the
CSV. That needs the Unreal engine and the DriveSim assets.

The MVP doc also needs fixing. Either (a) commit
the missing `vr_drive_wasd.py` referenced by the MVP doc so that doc stops
lying, or (b) update the MVP doc to match what's actually committed. Don't
leave the contradiction in place.

## Timeline anchors

- 2026-02-22: team/mentor registration (complete).
- 2026-03-22: first panel evaluation, 5 marks total (complete).
