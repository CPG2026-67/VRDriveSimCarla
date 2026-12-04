# Design Rationale

Evaluators on this capstone are deliberately pessimistic, and every design
choice below has to survive a "why not X instead" question. Each entry:
decision, alternatives considered, why rejected, known weaknesses (listed so
we don't get caught flat-footed defending them).

## 1. Why does this project deserve to exist? (research gap)

Claim: existing systems address pieces of this problem in isolation, none
unify them.

- **ADAS systems** (DriveWise, SMART VR, SafeRoadEdu) generate lessons or
  hazard scenarios but deliver feedback retrospectively, not during active
  driving.
- **LLM-based coaches** (Costa et al.'s conversational coach, PerVRML) show
  LLM personalization works, but Costa et al.'s feedback is post-lap, and
  PerVRML is for ML education, not driving safety.
- **VR training studies** manipulate predefined environment variables
  (eye-tracking studies), or in SMART VR's case add AI-driven hazard
  injection, but none embed continuous conversational tutoring inside a
  live VR driving session.
- **Driving-simulator plus AI systems** (DriveCoach, DriveWise, Virtual
  Driving Instructor) consistently layer personalization as a modular
  overlay consuming simulator telemetry after the fact, rather than as an
  integrated, real-time, in-simulator feature.

Gap: no system embeds LLM conversational tutoring into a live driving
simulation, treats ADAS-style detection as instructional rather than purely
reactive, and unifies immersive VR with adaptive real-time feedback in one
closed loop. This project's contribution is that integration, not any single
component in isolation. Full citations: [`README.md`](README.md) points to
`proposal.pdf`, references section (IEEE format).

Known weakness: the literature survey is necessarily incomplete (four
themes, roughly 9 sources); an evaluator can always cite one more paper. The
honest response is that the pattern across all four themes (isolation,
retrospective feedback) is the load-bearing claim, not exhaustive coverage
of the field.

## 2. Fork CARLA (Unreal-integrated) instead of client-only PythonAPI

Decision: work inside a full CARLA/Unreal source fork rather than treating
CARLA as an external server hit only through its Python client API.

Alternatives considered:
- PythonAPI-only, stock CARLA binary: no Unreal source changes at all,
  everything (VR pawn, HMD tracking, cockpit rendering) built as a separate
  Unreal project talking to CARLA over the network.
- Other simulators: AirSim (Unreal-based, but drone-first, weaker traffic
  AI), LGSVL/SVL Simulator (discontinued upstream), or a from-scratch
  Unreal driving scene with no traffic/physics engine at all.

Why rejected:
- A separate Unreal project synced only via the client API adds a full extra
  network hop (and a second Unreal instance) for something that already
  runs inside Unreal in CARLA's own source tree. CARLA's Unreal integration
  already exposes the pawn/actor/camera system we need. Forking lets
  `VRDrivePawn` possess a real `ACarlaWheeledVehicle` directly, in-process.
- AirSim's traffic and road-network tooling is materially weaker than
  CARLA's for an urban driving-training scenario, LGSVL is unmaintained,
  and building physics/traffic from scratch is out of scope for an
  8-credit capstone timeline.

Known weaknesses:
- We now carry the maintenance burden of a large upstream codebase
  (LibCarla, full Unreal integration) that we did not author. See the
  ours-vs-upstream table in [`../CLAUDE.md`](../CLAUDE.md). Any upstream
  CARLA bug is now ours to work around.
- Merging future upstream CARLA updates into a fork with local Unreal C++
  changes (`VRDrivePawn`, `DriveSimGameMode`) is nontrivial. We've scoped
  our changes to new files plus minimal edits (`CMakeLists.txt`,
  `CarlaUnreal.Build.cs`) to keep future rebases tractable.

## 3. Unreal Engine and Meta Quest 3 for VR

Decision: Unreal Engine native VR rendering, targeting Meta Quest 3 over PC
link/streaming, rather than a 3-monitor desk-sim setup or a different
headset.

Alternatives considered: traditional triple-monitor sim rig (the industry
baseline this proposal explicitly contrasts against), other headsets (Valve
Index, PICO 4, HTC Vive), building VR in Unity instead of Unreal.

Why rejected:
- Triple-monitor setups don't provide head tracking or stereo depth, which
  is the core immersion claim of the proposal (see [`README.md`](README.md):
  the premise is that immersion changes learner behavior, not just field of
  view).
- Given the 10,000 INR hardware reimbursement cap, online purchases only, a
  new standalone headset is out of budget on its own. The project instead
  depends on team-owned or borrowed Quest 3 hardware, and the reimbursed
  budget goes to the input hardware (wheel/pedals/shifter) instead. Quest 3
  was chosen because at least one team member already had access to one,
  avoiding a purchase entirely.
- CARLA's Unreal integration is native Unreal C++. Adding a Unity VR layer
  would mean bridging two engines instead of one, with no offsetting
  benefit.

Known weaknesses:
- Relying on a team-owned headset rather than a procured one means the demo
  hardware isn't independently verifiable by evaluators without the team
  present. Flagged honestly rather than hidden.
- Quest 3 PC-link streaming (versus a wired link) adds its own
  motion-to-photon latency on top of the render pipeline. This is a real
  constraint on the system, not eliminated by the design (see Constraints
  in [`architecture.md`](architecture.md)).

## 4. AI instructor: rule engine plus LLM split (not pure LLM, not pure rules)

Decision: a deterministic rule engine performs event detection (speeding,
lane departure, collision, harsh braking) from telemetry. Only the phrasing
of feedback for a detected event is handed to an LLM.

Alternatives considered:
- Pure LLM: stream raw telemetry to an LLM every tick and let it decide both
  whether something is wrong and what to say.
- Pure rule-based: canned template strings per event type, no LLM at all.

Why rejected:
- Pure-LLM event detection is unacceptable for a real-time safety-adjacent
  feedback loop. LLM latency and non-determinism mean an actual collision
  could go undetected or get flagged inconsistently. Numeric threshold
  checks (speed over limit, lateral offset over lane half-width, etc.) are
  cheap, deterministic, and auditable, which is exactly what detection
  needs to be.
- Pure rule-based feedback (canned strings) is what existing ADAS systems
  already do (see section 1). It's the reactive-warning pattern the
  literature review identifies as insufficient. It doesn't give
  context-aware, personalized coaching, which is the proposal's actual
  differentiator.

Known weaknesses:
- The rule engine's thresholds are themselves a judgment call (what counts
  as "harsh" braking?). These need to be justified with either domain
  literature or empirical tuning during testing, not asserted.
- The LLM sits on the critical path for feedback delivery even though it's
  not on the critical path for detection. If the LLM API is slow or
  unavailable, the system needs a fallback (template feedback) rather than
  silently failing. This fallback is a design requirement, not yet
  confirmed implemented (see [`status.md`](status.md)).

## 5. Telemetry transport: ZMQ/WebSocket

Decision: a message-based high-frequency state stream (ZeroMQ or WebSocket)
between the CARLA/Simulation Bridge process and the downstream consumers (VR
frontend, AI instructor, data logger), rather than direct in-process
function calls or a shared database.

Alternatives considered: direct in-process calls (single monolithic
process), a shared database/table polled by consumers, gRPC.

Why rejected:
- In-process calls would force the VR frontend (Unreal), AI instructor
  (Python plus LLM API calls), and data logger into the same
  process/language, which conflicts with CARLA's own client/server
  architecture and with the module-boundary rationale in
  [`architecture.md`](architecture.md): each consumer needs to be
  independently testable and restartable.
- A polled database adds latency proportional to poll interval, which
  directly fights the real-time requirement. A pub/sub stream pushes
  updates as they happen.
- ZMQ/WebSocket were picked over gRPC for lower setup overhead, and because
  CARLA's own ecosystem already leans on lightweight pub/sub patterns for
  telemetry-style data. gRPC's schema/codegen overhead isn't justified for
  an 8-credit capstone timeline.

Known weaknesses: message-based transport has no delivery guarantee by
default (dropped frames under load). This is an accepted tradeoff for
telemetry, a dropped frame just means one skipped sample, not corrupted
state, but would not be acceptable if control commands used the same
channel. That's why the return path (Input Service to CARLA) is a direct
API call, not routed through this stream.

## 6. CARLA synchronous mode for deterministic timing

Decision: run CARLA in synchronous mode, where the simulator only advances a
fixed timestep when explicitly ticked by the client, rather than CARLA's
default asynchronous (real-time, server-driven) mode.

Why: deterministic frame timing means telemetry, event detection, and VR
frame delivery can all be reasoned about against a fixed, known simulation
step. That's required for reproducible test sessions ("documented test
sessions" in `status.md` implies repeatable conditions) and for the event
rule engine to correctly attribute detected events to a specific simulated
moment rather than a jittery wall-clock sample.

Alternatives considered: asynchronous mode (CARLA's default), simpler to set
up (no client-side tick loop), matches upstream CARLA examples.

Why rejected: asynchronous mode ties simulation speed to real wall-clock
time regardless of whether all consumers (VR render, event detection, LLM
call) keep up, which can silently desync telemetry from what the VR headset
is currently displaying. Exactly the kind of inconsistency a pessimistic
evaluator would probe for in a live demo.

Known weakness: synchronous mode means the whole system throughput is gated
by the slowest tick consumer. If the LLM call or VR render blocks the tick
loop, the simulation stalls rather than degrading gracefully. That's why the
LLM call must be decoupled from the synchronous tick (fire-and-forget via
the telemetry stream in section 5, not called inline), a constraint the
implementation must respect.
