# CLAUDE.md - VR-Operated Driving Simulator (Capstone)

> ## EVALUATORS ARE OVERLY PESSIMISTIC - EVERYTHING MUST BE JUSTIFIABLE
> This is an 8-credit Thapar capstone judged by deliberately skeptical evaluators.
> Every design decision, number, and claim must survive hostile questioning with
> an explicit alternatives-considered-and-tradeoffs answer on the record.
> Before defending or changing any architectural choice, read
> [`capstone/design-rationale.md`](capstone/design-rationale.md).
> Never invent capabilities or metrics the code can't back up; an unsupported
> claim is worse than an honest "not yet." The canonical scope is the submitted
> proposal ([`capstone/proposal.pdf`](capstone/proposal.pdf),
> [`capstone/proposal_extracted.txt`](capstone/proposal_extracted.txt)), not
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

## What is a "capstone project"?

A capstone project is a solution to a real-world problem that applies a "cap"
over the Software Development Life Cycle (SDLC) and other skills learned
during the 1st, 2nd, and 3rd years of Computer Engineering. It inculcates
cross-disciplinary knowledge that can be comfortably criticised and developed
further, whether as a startup, a patent, or a publication. That's the bar
this repo is held to. See [`capstone/README.md`](capstone/README.md).

## What this is

A VR-based driving-training simulator: physical driving hardware (steering
wheel, pedals, shifter) feeds **CARLA** for vehicle dynamics and traffic,
streamed through **Unreal Engine** to a **Meta Quest 3**, with an
**LLM-powered AI instructor** that detects driving errors in real time and
delivers voice feedback, plus post-session reports and adaptive difficulty.
The novelty is unifying these pieces (sim, immersive VR, real-time LLM
tutoring); existing systems only do them in isolation. See
[`capstone/design-rationale.md`](capstone/design-rationale.md).

## CRITICAL: this repo is a fork of upstream CARLA

The vast majority of this tree (`LibCarla/`, `PythonAPI/carla/`, most of
`Unreal/`, all of `Docs/` except our one file, `CMake/`, `Ros2Native/`,
`Import/`, `Examples/`) is upstream CARLA (CarlaUE5 branch). Do not edit
upstream code unless a task explicitly requires it; treat it as a vendored
dependency. Everything the capstone team actually owns is listed below.

| Capstone-owned path | What it is |
|---|---|
| `capstone/` | This doc set (README, architecture, design-rationale, status, proposal) |
| `Unreal/CarlaUnreal/Source/CarlaUnreal/VRDrivePawn.{h,cpp}` | VR pawn: HMD camera plus Enhanced Input driving, possesses a CARLA vehicle |
| `Unreal/CarlaUnreal/Source/CarlaUnreal/DriveSim/DriveSimGameMode.{h,cpp}` | Game mode; sets default pawn to Blueprint `/Game/DriveSim/BP_User` |
| `PythonAPI/examples/spawn_vehicles.py` | Spawns N autopilot NPC vehicles; never touches the hero car |
| `Util/Launch-Carla.cmd` | Windows launch helper (`cmake --build Build --target launch`) |
| `Util/Track-UnrealLaunchLogs.ps1` | Tails Unreal launch logs |
| `Docs/capstone_vr_training_mvp.md` | Reduced-scope MVP note (see status caveat below) |

If you add capstone code, keep it in these islands (or a clearly-named new
one) and update this table. Don't scatter it into upstream folders.

## Architecture at a glance

Hardware feeds the Input Service (Python), which drives the CARLA server
(physics and traffic, synchronous mode), which publishes a telemetry stream
(ZMQ/WebSocket) into the Simulation Bridge (state sync plus event detection),
which fans out to the Unreal VR frontend (Quest 3), the AI Instructor
(rules plus LLM, voice output), and the Data Logger (reports). Full 8-step
pipeline, diagram, and boundary rationale:
[`capstone/architecture.md`](capstone/architecture.md).

## Build and run

CARLA is a large C++/Unreal build; use the standard CARLA flow, don't
hand-roll it.

```bash
# One-time setup (fetches deps, builds). Linux / Windows:
./CarlaSetup.sh                 # Linux
CarlaSetup.bat                  # Windows
# Build and launch the editor (upstream CARLA cmake targets):
cmake --build Build --target launch     # Util/Launch-Carla.cmd wraps this on Windows

# Spawn NPC traffic against a running CARLA server (port 2000):
python PythonAPI/examples/spawn_vehicles.py -n 30
```

- Use a Python 3.11 venv for the PythonAPI examples (per the MVP note).
- `Docs/capstone_vr_training_mvp.md` references `PythonAPI/examples/vr_drive_wasd.py`
  as the demo entry point. That script is not yet committed. Treat it as a
  TODO, not a working command. See [`capstone/status.md`](capstone/status.md).
- Refer to upstream `Docs/build_carla.md` for full build prerequisites.

## Current status

MVP scaffolding only: NPC traffic spawner works, VR pawn and game mode exist
as Unreal C++ scaffolding, and hardware, LLM instructor, telemetry stream,
and Quest 3 streaming are not built yet. Honest done-vs-pending breakdown and
the canonical (proposal PDF) deliverables:
[`capstone/status.md`](capstone/status.md).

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
