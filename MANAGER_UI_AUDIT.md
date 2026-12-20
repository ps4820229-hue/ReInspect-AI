# Manager UI audit — 19 December 2026

This revision continues the existing ReInspect project. The latest manager-only request overrides earlier resident-redesign scope. The original industrial archives remain references; their source directories and robot services were not changed.

## Recovery and preserved behavior

Before changes, a source ZIP, consistent development SQLite backup and resident-file hashes were captured in the sibling `.reinspect-recovery/manager-production-20261219-184410` directory. That private recovery material is deliberately excluded from distribution. Existing development storage stays in `.runtime`; clean manager storage is `.runtime-production`. The existing manager identity/password hash is retained in the clean workspace. Resident source and built assets were not rebuilt or modified: 28 file hashes match the checkpoint.

The original development records still contain 4 complaints, 4 work orders, 9 missions, 9 observations and 4 verifications. None were copied into production. The new workspace initially has one manager identity and an unconfigured property, with zero robots, residents, maps, operational records or model outputs. See `verification/manager-production-preservation.json` for counts.

## Findings and corrections

| Area | Finding in prior manager | Correction |
|---|---|---|
| Navigation | Collapsed dimensions and scrolling could clip icons/active backgrounds | Independent 72px/256px flex sidebar; non-scrolling header/account; scrolling nav with `min-height:0`; 44px targets and centered icons outside scrollbar |
| Product hierarchy | Technical simulation/fleet details dominated decisions | Five linked manager metrics, action centre, property overview, independent fleet health and timestamped activity |
| Data origin | Development fixtures and generated history appeared in the working manager | Separate database and startup mode; validation rejects simulated records; production controls cannot reset/replay or approve dispatch |
| Branding | Generic robot-face imagery | Architectural scan brand and three industrial AMR SVG assets; actual equipment-photo support |
| Maps | Demonstration geometry was unsuitable as a real property map | Attached PGM/PNG + safe YAML metadata, standard origin/yaw projection reused from existing geometry, layers, configured zones/docks, zoom/pan/fit and honest empty states |
| Equipment | Connection and measurements needed clearer separation | Inventory registration independent of telemetry; unknown metrics remain N/A; declared hardware clearly distinguished from detected capability |
| Repairs | Missing operational assignment/deadline detail | Assignment, priority, due/escalation dates, instructions and private notes, table/Kanban, assignment history and manager-on-behalf attribution |
| Verification | AI recommendation and final resolution were easy to confuse | Repair-submitted, reinspection, manager-approval and verified-closure labels separated; comparison and explicit final manager decision retained |
| Settings/reporting | Developer utilities in ordinary workflows | Eleven business settings sections; current-property report filters, real CSV/PDF and calculation notes |

Initial browser checks caught a scrollbar reducing collapsed target width, off-center icons, and native date input updates not persisting through the form. All three were corrected and rechecked. Bounding-box overlays now follow the original image aspect ratio rather than a cropped thumbnail.

## Reuse

Retained authentication/session logic, role/property checks, core complaints/work-order/verification services, relational models, protected evidence component, accessible modal/focus behavior, React Query/live invalidation, ORBIT tooltip patterns, bundled fonts and the existing map projection. The preserved development manager is routed through `LegacyManager.tsx`; production uses the new manager views. No original industrial runtime or absolute reference path is required.

## Evidence

`screenshots/manager-production/before/` contains 13 pre-redesign captures from the prior audited running build. `after/` contains all 13 clean manager pages in light/collapsed and dark/expanded presentations plus responsive examples. These are different data environments by design: development history remains visible only in the before set. `isolated-qa/` contains explicitly synthetic workflow examples and must never be presented as hardware evidence.

See `MANAGER_TEST_RESULTS.md` for executed checks and the outstanding native browser-zoom limitation. This is a locally runnable manager release, not a claim of commissioned hardware or public production deployment.

Final accessibility correction: mobile navigation becomes inert/hidden to accessibility tools when closed, traps focus while open and restores the menu focus on Escape. The drawer has no moving transition target. Responsive checks now assert the expected page heading as well as the measured dimensions.
