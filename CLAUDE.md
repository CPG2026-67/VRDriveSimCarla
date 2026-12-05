# CLAUDE.md - VR-Operated Driving Simulator (Capstone)

> ## EVALUATORS ARE OVERLY PESSIMISTIC - EVERYTHING MUST BE JUSTIFIABLE
> This is an 8-credit Thapar capstone judged by deliberately skeptical evaluators.
> Every design decision, number, and claim must survive hostile questioning with
> an explicit alternatives-considered-and-tradeoffs answer on the record.
> Before defending or changing any architectural choice, read
> [`project/design-rationale.md`](project/design-rationale.md).
> Never invent capabilities or metrics the code can't back up; an unsupported
> claim is worse than an honest "not yet." The canonical scope is the submitted
> proposal ([`project/proposal.pdf`](project/proposal.pdf),
> [`project/proposal_extracted.txt`](project/proposal_extracted.txt)), not
> aspirational notes elsewhere.

## No AI fingerprints, ever

This rule overrides convenience, defaults, and habit. No exceptions.

- **Never mention Claude, Anthropic, "AI", "LLM-generated," or any assistant
  tool in a commit message, commit trailer, code comment, docstring, or any
  file in this repo.** No `Co-Authored-By: Claude`, no `Generated with`, no
  session links, no signature of any kind. Every commit reads like it was
  typed by a team member.
- Commit messages: plain, first-person-team or imperative mood, the way a
  research student or a startup engineer writes them. Short subject line,
  optional body explaining why, nothing else. No trailers besides the
  standard `Signed-off-by` if the repo already uses that convention.
- Code comments and docstrings: write them the way a CS student who knows the
  codebase would, terse and specific, never "AI-generated" boilerplate.
- If you are ever unsure whether something reads as AI-authored, rewrite it
  plainer and shorter until it doesn't.

## No em dashes, anywhere

The em dash character (the long dash used mid-sentence for a hard break) is
banned from code, comments, commit messages, documentation, and any output
you write to this repo. Use a period to end the sentence, a comma, a colon,
or a semicolon instead. A plain hyphen is fine for compound words and
ranges. This applies everywhere, no exceptions, including inside this file.

## Style: write like a person, not a template

Match the tone of a research student or startup engineer documenting their
own project: direct, a little informal, confident about what's done and
honest about what isn't. Avoid the tics of AI-generated prose: don't stack
bold labels on every line, don't chain arrow-separated fragments, don't pad
sentences with "furthermore" or "it is worth noting." Say the thing plainly
and move on.

## Capstone requirements

What the department and panels expect from any capstone (evaluation stages,
proposal and slide rules, report format, IEEE citations) is in the generic
wiki at [`Capstone/`](Capstone/README.md). Read
[`Capstone/AGENTS.md`](Capstone/AGENTS.md) before editing it; it stays free
of anything about this project, which lives in [`project/`](project/README.md).

## What this is

A VR-based driving-training simulator: physical driving hardware (steering
wheel, pedals, shifter) feeds **CARLA** for vehicle dynamics and traffic,
streamed through **Unreal Engine** to a **Meta Quest 3**, with an
**LLM-powered AI instructor** that detects driving errors in real time and
delivers voice feedback, plus post-session reports and adaptive difficulty.
The novelty is unifying these pieces (sim, immersive VR, real-time LLM
tutoring); existing systems only do them in isolation. See
[`project/design-rationale.md`](project/design-rationale.md).

## This repo combines three others

Team work from three repos is joined here so VR driving and feedback use the
same car. Make combined changes here, not in the source repos. Each author's
original commits are in this repo's history.

| Source repo (GitHub org `CPG2026-67`) | Imported commit | What came from it |
|---|---|---|
| `VRDriveSimCarla`, `capstone` | `51b18216b` | CARLA base and design docs |
| `VRDriveSimCarla-Gaurang`, `VRDriveSimCarla` | `f1ca8ad8b` | VR pawn, game mode, NPC spawner, Windows tools |
| `Carla_Driving`, `main` | `74b82ab14` | Driving feedback, now in `driving_feedback/` |

## CRITICAL: this repo is a fork of upstream CARLA

The vast majority of this tree (`LibCarla/`, `PythonAPI/carla/`, most of
`Unreal/`, all of `Docs/` except our one file, `CMake/`, `Ros2Native/`,
`Import/`, `Examples/`) is upstream CARLA (CarlaUE5 branch). Do not edit
upstream code unless a task explicitly requires it; treat it as a vendored
dependency. Everything the capstone team actually owns is listed below.

| Capstone-owned path | What it is |
|---|---|
| `project/` | Project docs (README, architecture, design-rationale, status, proposal) |
| `Capstone/` | Generic capstone wiki: department requirements, no project content |
| `driving_feedback/` | Rules, speech, CSV log, report and the `run_session.py` launcher |
| `pixi.toml`, `pixi.lock`, `docker-compose.yml` | Run and build commands |
| `Unreal/CarlaUnreal/Content/DriveSim/` | Team Blueprints and input assets. Tracked by Git, but still missing |
| `Unreal/CarlaUnreal/Source/CarlaUnreal/VRDrivePawn.{h,cpp}` | VR pawn: HMD camera plus Enhanced Input driving. Attaches to the `role_name:hero` car and follows the DReyeVR controller approach |
| `Unreal/CarlaUnreal/Source/CarlaUnreal/DriveSim/DriveSimGameMode.{h,cpp}` | Game mode; sets default pawn to Blueprint `/Game/DriveSim/BP_User` |
| `PythonAPI/examples/spawn_vehicles.py` | Spawns N autopilot NPC vehicles; never touches the hero car |
| `Util/Launch-Carla.cmd` | Windows launch helper (`cmake --build Build --target launch`) |
| `Util/Track-UnrealLaunchLogs.ps1` | Tails Unreal launch logs |
| `Docs/capstone_vr_training_mvp.md` | Reduced-scope MVP note (see status caveat below) |

If you add capstone code, keep it in these islands (or a clearly-named new
one) and update this table. Don't scatter it into upstream folders.

## What runs today

`run_session.py` reuses or spawns one `role_name=hero` car through the CARLA
API, starts `spawn_vehicles.py`, then runs the feedback loop on the hero. CARLA
copies the role to the Unreal tag `role_name:hero`, which the VR pawn looks for.
Python never controls the hero. Its client input would override the pawn's.

The server runs in asynchronous mode, so sessions aren't deterministic. Python
polls the CARLA API directly, with no ZMQ/WebSocket bridge, and speech plays on
the PC. This is an external client, so don't call it built into the simulator.

## Target architecture

This is the proposed design, not what runs today. Hardware feeds the Input
Service (Python), which drives the CARLA server (physics and traffic,
synchronous mode), which publishes a telemetry stream (ZMQ/WebSocket) into the Simulation Bridge (state sync plus event detection),
which fans out to the Unreal VR frontend (Quest 3), the AI Instructor
(rules plus LLM, voice output), and the Data Logger (reports). Full 8-step
pipeline, diagram, and boundary rationale:
[`project/architecture.md`](project/architecture.md).

## Build and run

CARLA is a large C++/Unreal build; use the standard CARLA flow, don't
hand-roll it.

On Linux, run these from the repo root. The stock commands use a prebuilt
CARLA 0.9.15, so they test the Python side but not our C++:

```bash
pixi run test             # offline checks
pixi run stock-server     # wait for it to load
pixi run stock-session    # terminal 2, drive with feedback; run pixi run voice once first
pixi run stock-stop
```

`stock-session` opens one resizable window: you drive the hero there and the
spoken feedback shows as subtitles on top. `stock-driver` is plain
manual_control with no feedback; don't run both, or there are two heroes.

The source build needs access to Epic's private engine repo. Run `image`,
`fetch-engine`, `fetch-content`, `up`, `build-engine`, `configure`, `build` and
`install-client` with `pixi run`. Then run `editor`, press Play, and run
`session`. Keep the engine in `../UnrealEngine5_carla` and never commit it. This
path hasn't been run yet. `CarlaSetup.sh` needs Ubuntu's `apt`.

The standard CARLA commands are:

```bash
# One-time setup (fetches deps, builds). Linux / Windows:
./CarlaSetup.sh                 # Linux
CarlaSetup.bat                  # Windows
# Build and launch the editor (upstream CARLA cmake targets):
cmake --build Build --target launch     # Util/Launch-Carla.cmd wraps this on Windows

# Spawn NPC traffic against a running CARLA server (port 2000):
python PythonAPI/examples/spawn_vehicles.py -n 30
```

- Pixi uses Python 3.10. The MVP note's Windows setup uses a Python 3.11 venv.
- `Docs/capstone_vr_training_mvp.md` references `PythonAPI/examples/vr_drive_wasd.py`
  as the demo entry point. That script is not yet committed. Treat it as a
  TODO, not a working command. See [`project/status.md`](project/status.md).
- Refer to upstream `Docs/build_carla.md` for full build prerequisites.

## Current status

Traffic, rule-based feedback, logs and reports work together on stock CARLA
0.9.15. The pawn changes that connect VR to the same hero haven't been compiled,
and the DriveSim assets are missing. Hardware input, the LLM instructor, the
telemetry stream and adaptive difficulty are not built yet. Honest
done-vs-pending breakdown and the canonical (proposal PDF) deliverables:
[`project/status.md`](project/status.md).

## Conventions

**Python:** `snake_case` funcs/vars, `PascalCase` classes, `UPPER_SNAKE`
consts; type hints on all signatures; Google-style docstrings; Black
`--line-length=100`; `ruff check`; catch specific exceptions, never bare
`except`; stdlib, then third-party, then local import order.

**Unreal C++:** follow UE naming already in the tree (`A`/`U`/`F`/`E`
prefixes, `UPROPERTY`/`UCLASS` macros, `TEXT()` literals). Match surrounding
CARLA style.

**Docs:** relative Markdown links (this is not an Obsidian vault, no
`[[ ]]`). IEEE citation format for any research/literature text.

**Ponytail default:** prefer the smallest change that works. Don't add
abstractions, dependencies, or files nobody asked for. Reuse upstream CARLA
APIs before writing new ones.
