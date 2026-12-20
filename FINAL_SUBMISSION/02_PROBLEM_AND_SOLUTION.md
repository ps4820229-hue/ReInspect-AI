# Problem statement and proposed solution

## Problem

A leaking pipe, damaged fixture or recurring cleanliness issue can generate several disconnected records. A resident sends a photograph, a manager forwards it, a worker asks for materials, and someone later marks the issue resolved. The original location, responsibility, evidence and resident response may no longer be visible together.

Introducing a robot or camera does not remove this coordination problem. A detection still needs context, permission, review and a responsible maintenance process. A saved map or fresh heartbeat also cannot establish that a robot is safe to move.

The intended users are residential associations, managed apartment communities and property teams coordinating repeated maintenance across shared areas. The underlying need is accountable resolution rather than another independent message channel.

## Proposed solution

ReInspect provides four applications over shared property-scoped data:

| Participant | Practical responsibility |
| --- | --- |
| Resident | Report an issue, attach authorised evidence, follow its history and respond to the outcome. |
| Manager | Triage issues, assign work, approve materials, review evidence and decide next steps. |
| Worker | Accept assigned work, update progress, request support and submit repair evidence. |
| Administrator | Configure access, maps, stations, workflows and explicitly scoped integration permissions. |

The software preserves the links between complaint, maintenance work, assignment, materials, evidence and review. Revision checks and durable histories help prevent stale decisions and make responsibility visible. A worker’s completion request leads to review rather than automatic proof of repair.

Property maps and fleet records add inspection context. Repeated transportation creates distinct reviewable occurrences with their own loading and receipt records. Read-only Jetson telemetry, camera sessions and passive AI ingestion have separate access and freshness rules. Physical operation remains guarded; this release preparation adds no movement authority.

## Evaluation plan

Software evaluation checks permissions, state transitions, persistence, visual behavior and installation. A later consented property pilot should measure resolution time, reopen rate, evidence usefulness, resident understanding and worker usability against a defined baseline. Hardware and AI measurements need their own labelled datasets, conditions and acceptance criteria. None of those field outcomes is inferred from passing application tests.
