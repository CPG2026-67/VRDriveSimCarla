# What is a "capstone project"?

A capstone project is a solution to a real-world problem that applies a "cap"
over the Software Development Life Cycle (SDLC) and the other skills learned
during the 1st, 2nd, and 3rd years of Computer Engineering. It inculcates
cross-disciplinary knowledge that can be comfortably criticised and developed
further as a startup, a patent, or a publication.

Concretely: this project is expected to demonstrate and defend the full
lifecycle, problem definition, literature survey, requirements, architecture,
implementation, testing, and evaluation, not just a working demo. An
evaluator probing any one of those stages should find a considered answer,
not a shrug. See [`design-rationale.md`](design-rationale.md) for the
decision-by-decision defense, and [`../CLAUDE.md`](../CLAUDE.md) for why that
posture (pessimistic evaluators, everything justifiable) governs how this
repo is written and worked on.

## This project, one paragraph

VR-Operated Driving Simulator (Training System): physical driving hardware
(steering wheel, pedals, shifter) feeds a Python input service, which drives
CARLA for vehicle dynamics and traffic simulation, streamed into Unreal
Engine for immersive VR rendering to a Meta Quest 3. An LLM-powered AI
instructor monitors telemetry for driving errors (speeding, lane discipline,
collisions, harsh braking) and delivers real-time voice coaching plus
post-session performance reports, with adaptive difficulty across sessions.

## Canonical sources

- [`proposal.pdf`](proposal.pdf): the submitted Capstone Project Proposal (CPG 67, March 2026). Canonical scope.
- [`proposal_extracted.txt`](proposal_extracted.txt): plain-text extraction of the same, for quick grepping and quoting.

## Doc index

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
