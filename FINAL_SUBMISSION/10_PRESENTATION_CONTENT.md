# Presentation content — ten slides

This is editable slide content, not a claim that a presentation file has been rendered. Use the included figures and real screenshots without substituting stock robot images for hardware evidence.

## Slide 1 — ReInspect AI

**A traceable path from a property issue to a reviewed outcome.**

- Four applications: administrator, manager, resident and worker.
- One shared property workflow, with scoped access and evidence.
- Prepared integration with inspection and fleet context.

Visual: `architecture/01-complete-ecosystem.png`.

Speaker note: Introduce the property maintenance problem and the team’s actual division of software and Jetson responsibilities. Do not add an institution, partner or award without verification.

## Slide 2 — The problem

- Reports, assignments, materials and repair evidence become disconnected.
- Residents lack status; workers lack context; managers need proof before closure.
- A robot detection creates another handoff unless it joins the maintenance process.

Visual: complaint lifecycle, `architecture/06-resident-complaint.png`.

Speaker note: Describe a familiar maintenance example. Do not present invented survey figures.

## Slide 3 — The proposed solution

- Residents report and follow private requests.
- Managers assign, approve and review.
- Workers accept, progress and submit evidence.
- Administrators configure maps, access and integration scope.

Visual: four screenshots with role captions from `screenshots/`.

Speaker note: Explain that the views use linked backend records, not independent lists.

## Slide 4 — From complaint to verified work

- Report → triage → assignment → repair evidence → review → resident update.
- Revision checks protect decisions made from stale screens.
- Reopening preserves the history.

Visual: `architecture/07-worker-maintenance.png` and a maintenance screen.

Speaker note: Human repair and review remain explicit. AI does not automatically certify success.

## Slide 5 — Maps and repeated transportation

- Versioned maps and shared stations provide context.
- Finite recurring requests are reviewed rather than self-approved.
- Every cargo occurrence needs its own loading and receipt confirmation.
- Physical movement remains disabled pending separate commissioning.

Visual: `screenshots/admin-maps.jpg` and `architecture/08-material-delivery.png`.

Speaker note: Separate implemented scheduling from unmeasured physical transport.

## Slide 6 — Edge AI and private camera design

- Intended hardware: Jetson Orin Nano 8GB and FINGERS USB webcam.
- One acquisition owner feeds local inference and an authorised video branch.
- Live viewing starts explicitly; evidence and viewing have separate permission checks.
- Stale video is cleared; missing measurements remain unavailable.

Visual: `architecture/03-camera-local-ai.png` or `04-on-demand-streaming.png`.

Speaker note: 640×480 at up to 15 FPS is the target profile. No physical FPS, latency or model accuracy result is claimed.

## Slide 7 — Engineering and access boundaries

- React/TypeScript applications, FastAPI, SQLAlchemy and Alembic.
- Backend role, property, ownership and revision checks.
- Versioned integration contracts preserve existing clients.
- Read-only telemetry cannot become movement authority.

Visual: `architecture/09-role-permissions.png`.

Speaker note: Logical access isolation is implemented; production security needs deployment review.

## Slide 8 — Verified software evidence

- Recorded v2 milestone: 576 backend tests and 59 JavaScript tests passed.
- Separate utility and publisher runs: 20 and 14 tests passed.
- 318 responsive cases covered 40 application routes.
- Clean-extraction setup and migration preservation were exercised.

Visual: concise results table from `06_VERIFIED_RESULTS.md`.

Speaker note: Label the checkpoint date, distinguish overlapping focused suites, and show the final release validation separately. These are software checks, not hardware benchmarks.

## Slide 9 — Impact and business model

- Intended benefits: clearer responsibility, traceable decisions and useful evidence.
- Proposed property subscription, with optional onboarding and support.
- Pilot measures: resolution time, reopen rate, usability and cost to support.
- No customer, revenue, savings or adoption claim is made.

Visual: resident and worker screens; no invented financial chart.

Speaker note: Describe what a pilot must validate before pricing or outcome claims.

## Slide 10 — Current status and next acceptance

- Runnable application software and distribution materials are prepared.
- Codex 1 completes Jetson connectivity independently.
- Next: physical privacy/timestamp/media tests, model evaluation and calibrated sensor commissioning.
- Field pilot follows reviewed safety, access and recovery checks.

Visual: `architecture/02-jetson-hardware.png`, with pending boundaries visible.

Speaker note: End with the concrete implemented maintenance workflow and the remaining evidence required for physical operation. Do not imply competition preparation commissioned the robot.
