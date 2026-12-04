# System Architecture

Related: [`design-rationale.md`](design-rationale.md) for why each boundary
below sits where it does. [`status.md`](status.md) for what's actually built.

## Data-flow diagram

```
┌─────────────────────────────────┐
│   [ Wheel / Pedals / Shifter ]  │
│         (USB Hardware)          │
└───────────────┬─────────────────┘
                │
                ▼
┌─────────────────────────────────┐
│      Input Service (Python)     │
│   - Normalize control values    │
│   - Calibration & deadzone      │
└───────────────┬─────────────────┘
                │
                ▼
┌─────────────────────────────────┐
│         CARLA SERVER            │
│  ┌───────────────────────────┐  │
│  │ - Physics                 │  │
│  │ - Traffic                 │  │
│  │ - Environment             │  │
│  └───────────────────────────┘  │
└───────────────┬─────────────────┘
                │
                ▼
┌─────────────────────────────────┐
│   State Stream (ZMQ/WebSocket)  │
│      High-frequency telemetry   │
└───────────────┬─────────────────┘
                │
                ▼
┌─────────────────────────────────┐
│       Simulation Bridge         │
│  ┌───────────────────────────┐  │
│  │ - Sync state               │  │
│  │ - Event detection          │  │
│  └───────────────────────────┘  │
└───────────────┬─────────────────┘
                │
        ┌───────┼───────┐
        │       │       │
        ▼       ▼       ▼
┌───────────┬───────────┬───────────┐
│ Unreal VR │    AI     │   Data    │
│ Frontend  │ Instructor│  Logger   │
│           │(LLM+Rules)│(Analytics)│
└─────┬─────┴─────┬─────┴─────┬─────┘
      │           │           │
      ▼           ▼           ▼
┌───────────┬───────────┬───────────┐
│Meta Quest │  Voice    │  Reports  │
│     3     │  Output   │           │
└───────────┴───────────┴───────────┘
```

## The 8-step pipeline

1. **User inputs via steering wheel, pedals, shifter.** Physical USB driving
   hardware provides real-world control input, with calibration for deadzones
   and per-device sensitivity curves.
2. **Inputs processed by Input Service into CARLA.** A Python service
   normalizes control values (throttle, steer, brake) and forwards commands
   to CARLA via its API.
3. **CARLA generates real-time vehicle state data.** The simulator handles
   physics, traffic AI, and environment rendering in synchronous mode for
   deterministic frame timing (see rationale doc).
4. **Data streamed to backend via WebSocket/ZMQ.** A high-frequency telemetry
   stream publishes vehicle state and world data to downstream consumers.
5. **Event detection and rule engine identify driving errors.** Middleware
   analyzes telemetry to detect collisions, lane departures, speed
   violations, and other infractions.
6. **LLM generates natural feedback.** A context-aware language model
   produces personalized instruction based on detected events and driving
   performance.
7. **Feedback delivered via VR interface and voice output.** The Unreal VR
   frontend renders to the Meta Quest 3 while a TTS system delivers
   real-time voice guidance.
8. **Data logged for analysis and reporting.** Telemetry is captured for
   post-session analytics, progress tracking, and adaptive difficulty
   adjustment.

## Module boundaries

The pipeline is deliberately split into five modules with narrow,
single-direction interfaces rather than one monolithic simulation loop:

| Module | Responsibility | Talks to |
|---|---|---|
| Input Service | Hardware I/O, calibration, normalization | CARLA API only |
| CARLA Server | Physics, traffic, world state | Input Service (control), Simulation Bridge (state) |
| Simulation Bridge | State sync, event detection, rule engine | CARLA (in), 3 consumers below (out, fan-out) |
| VR Frontend / AI Instructor / Data Logger | VR rendering, LLM coaching, analytics | Simulation Bridge only |

**Why this boundary:** the Simulation Bridge is the only place that reads raw
CARLA state, so event-detection logic lives in one auditable location
instead of being duplicated across the VR frontend, LLM, and logger. Each
downstream consumer only needs the bridge's normalized telemetry/event
contract, not CARLA's API, so for example the LLM instructor can be
developed and unit-tested against recorded telemetry without a running
CARLA/Unreal session at all.

## Assumptions

- Compatible driving hardware (steering wheel, pedals, shifter) is connected
  to a host PC running the simulation.
- The user has VR-capable hardware (Meta Quest 3 with PC link/streaming
  support).
- CARLA can be reliably interfaced with external modules for input, state
  streaming, and control at the required rate.
- The LLM instructor can generate context-aware responses within an
  acceptable latency for real-time guidance.

## Constraints

- **Hardware variability.** Different wheel/pedal models may require
  per-device calibration and handling.
- **Real-time performance.** Strict latency limits apply across input
  processing, simulation, VR rendering, and AI feedback. These are
  constraints the design must respect, not guarantees the proposal makes
  (see [`status.md`](status.md) for what is and isn't quantified as a
  deliverable).
- **Integration complexity.** CARLA, Unreal Engine, and external services
  (LLM, TTS, logger) must stay synchronized across process/network
  boundaries.
- **LLM reliability.** LLM-based components may require internet
  connectivity or significant local compute, and must be constrained
  (rule-engine gating, prompt scoping) to avoid unreliable or hallucinated
  output reaching the driver.
- **Non-intrusiveness.** AI guidance must remain supportive, not overload or
  distract the user during active driving.
