# Defending decisions

This page is team practice, not a department rule. Nothing in `sources/`
describes how panels question students. It records how we prepare for panels
that are skeptical on purpose.

The working rule: every design choice, number and claim in a report or on a
slide has an answer on file for "why this, and what else did you consider?"
An honest "not built yet" holds up better than a claim the code can't back.

What a panel can probe at each stage of the lifecycle:

| Stage | Questions to have answers for |
|---|---|
| Problem | Who has this problem? What evidence shows it's real? Why now? |
| Literature | What exists already, and what exactly is the gap? Have you read the papers you cite? |
| Requirements | Which requirements are measurable? Where does each number come from? |
| Architecture | What alternatives did you reject, and why? What is the weakest part of the design? |
| Implementation | Can you show it running? Which parts are stubbed or incomplete? |
| Testing | How do you know it works? What did you measure, and against what baseline? |
| Evaluation | Did you meet each approved objective? If not, why not, and what changed? |

Keep one written decision record per major choice: the decision, the
alternatives, why each one was rejected, and the known weaknesses. Bring the
approved objectives and the promised deliverables to every evaluation, since
those are what the panel scores against.
