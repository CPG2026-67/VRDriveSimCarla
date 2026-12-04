# VR-Operated Driving Simulator (Training System)

Physical driving hardware (steering wheel, pedals, shifter) feeds a Python
input service, which drives CARLA for vehicle dynamics and traffic
simulation, streamed into Unreal Engine for immersive VR rendering to a Meta
Quest 3. An LLM-powered AI instructor monitors telemetry for driving errors
(speeding, lane discipline, collisions, harsh braking) and delivers real-time
voice coaching plus post-session performance reports, with adaptive
difficulty across sessions.

This folder holds the project's own docs. For what a capstone is and what
evaluators expect from one, see the generic wiki in
[`../Capstone/`](../Capstone/README.md). The feedback code lives in
[`../driving_feedback/`](../driving_feedback/README.md).

## Canonical sources

- [`proposal.pdf`](proposal.pdf): the submitted Capstone Project Proposal (CPG 67, March 2026). Canonical scope.
- [`proposal_extracted.txt`](proposal_extracted.txt): plain-text extraction of the same, for quick grepping and quoting.

## Docs

- [`architecture.md`](architecture.md): the 8-step pipeline, data-flow diagram, module boundaries.
- [`design-rationale.md`](design-rationale.md): every major design decision, alternatives considered, why rejected, known weaknesses.
- [`status.md`](status.md): canonical deliverables, execution-plan phase, implemented vs pending.

## Team

BE Third Year, Computer Engineering, Thapar Institute of Engineering and
Technology, Patiala. CPG No. 67.

| Roll No | Name | Role |
|---|---|---|
| 102323043 | Gaurang Gupta | VR Engineer |
| 102303187 | Krish Rally | Backend Engineer (Python) |
| 102303754 | Ikansh Mahajan | Hardware Integration (Python) |
| 102317182 | Ruhaan Khanna | LLM Engineer |
| 102317183 | Ayush Chaudhry | LLM Engineer |

Mentor: Dr. Prashant Singh Rana (Assistant Professor). Co-mentor: Dr. Shabnam
Bawa (Assistant Professor, Contractual-II).
