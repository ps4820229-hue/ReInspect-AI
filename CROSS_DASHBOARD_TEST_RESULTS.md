# Cross-dashboard test results

Date: 20 December 2026. All new regression records are confined to disposable test storage. The browser instance uses an isolated loopback backend and separately built frontends. No operational observation, complaint, task, camera grant or delivery was created for this audit.

## Recorded results

| Check | Recorded result | Evidence |
| --- | --- | --- |
| Focused workflow, ecosystem and camera backend regression | **49 passed** in 42.62 seconds | `tests/test_operational_workflow_audit.py`, `test_final_ecosystem.py`, `test_camera_access.py`, `test_ecosystem_completion.py` |
| Final targeted compatibility and workflow regression | **15 passed** in 10.27 seconds | Exact pre-existing schema compatibility plus the final versioned inbox and maintenance implementation |
| Existing integration contract checkpoint | **Pass:** 63 frozen files and 5 authentication definitions unchanged | `scripts/check-contract-freeze.py` |
| All four applications' TypeScript checks | **Pass** | `npm run typecheck` |
| All four isolated frontend builds | **Pass** | Administrator, manager, resident and worker production builds |
| Responsive browser route matrix | **318 passed, 0 failed; no recorded browser errors** | `verification/workflow-audit/responsive-cases.json` |
| Focused four-dashboard browser interactions | **41 passed**: administrator 16, manager 9, resident 8, worker 8 | `verification/workflow-audit/browser-interactions.json` |
| AI notification-to-maintenance browser interactions | **5 passed** | `verification/workflow-audit/inspection-browser.json` |
| JavaScript regression | **66 passed, 0 failed** | `verification/workflow-audit/role-controls-regression.json` |
| Camera publisher reference regression | **13 passed, 1 optional real-media test skipped** | `verification/workflow-audit/role-controls-regression.json`; optional WebRTC dependencies are not installed in this test environment |
| Source control inventory | 72 source files; 1,203 source controls inventoried | `verification/workflow-audit/source-control-inventory.json` |
| Full final backend and archive validation | Final results must be recorded after completion | Release gate; do not infer a pass from the focused suites |

The control inventory includes retained legacy source. It is not a count of successfully clicked active controls. Likewise, the responsive matrix establishes rendered route/layout checks; it does not independently prove every dialog submission or physical operation.

## Browser matrix

Browser logins use each application's actual login form. Matrix widths are **390, 768 and 1440 pixels**, with light and dark themes. Resident and worker views include English and Tamil. Administrator and manager routes are tested in their existing English interfaces.

| Application | Distinct routes | Matrix cases | Covered route groups |
| --- | --- | --- | --- |
| Administrator | 12 | 72 | Overview, maps/stations, workflows, configuration, settings, notifications, robot control, fleet, diagnostics, queue, reports, users |
| Manager | 15 | 90 | Overview, complaints, maintenance, verification, robots, AI inspections, map, missions, cleaning, deliveries, residents, technicians, reports, notifications, settings |
| Resident | 6 | 72 | Home, report issue, own requests, request detail, notifications, profile |
| Worker | 7 | 84 | Home, assigned tasks, task detail, history, supplies, notifications, profile |

Recorded checks include page heading/render, horizontal overflow, visible controls, unusually small text and browser errors. Use the machine-readable case file for the exact route/theme/language/width combination. Screenshots are under `screenshots/workflow-audit/`.

The separate 41-check interaction run exercises actual inbox pagination or mobile load-more, ordering, deletion and undo, mark-all-read, refresh persistence, empty search and offline/reconnection recovery. Administrator camera interactions verify that grant submission is disabled before explicit acknowledgement, evidence permission is separate, the countdown advances, opening renewal does not extend a grant, a new explicit renewal can permit evidence, and revocation disables both permissions. All grant mutations are isolated test records.

The five AI browser checks verify the notification opens its correct private source, maintenance remains disabled without the two human attestations, explicit confirmation creates or links maintenance, the association persists after refresh and its link opens the filtered work-order workspace. This browser fixture is not an actual AI finding or spatial observation.

The first broad backend run identified an exact-schema compatibility regression in an attempted optional inbox body field. That approach was replaced with a separate version 2 route and the original version 1 schema restored. The final targeted compatibility tests pass; the full final rerun is the remaining authoritative broad gate.

## Workflow acceptance coverage

| Journey | Assertions |
| --- | --- |
| Uncertain observation received | Manager notified once; repeated event idempotent; confidence and unknown location retained; no automatic ticket |
| Human confirmation | Evidence must exist; explicit boolean attestations required; legitimate active shared location and registered floor checked; dismissed review cannot be silently confirmed |
| Duplicate prevention | Same source confirmation returns same ticket; repeated source frames at the same open location/category reuse one ticket; provenance retains both observations |
| Assignment and repair | Priority/deadline, notification, accept/start/pause/resume, progress and repair evidence, completion awaiting verification |
| Independent review | Manager can reopen a continuing issue; a later repair requires new independent verification before final close; task and maintenance history retained |
| Evidence privacy | Worker cannot fetch manager-only passive evidence or see private manager notes; source images are not copied into task responses |
| Resident lifecycle | Invitation/contact verification/approval/unit association, own reporting and images, private access boundaries, updates, feedback and reopening through existing ecosystem tests |
| Worker support | Blockage, materials request, manager decision and assigned supplies workflow through existing worker/delivery regression |
| Delivery scheduling | Configured locations, quantities/capacity, identity-bound loading/receipt, cancellation, recurrence and history through existing delivery/scheduling tests; no physical success inferred |
| Camera access | Role denial, explicit bounded grants, separate evidence permission, expiry/logout/revocation, multiple viewers, stale frames, privacy changes, publisher binding and video-only signaling |
| Inbox consistency | Owner and property restrictions, mark-read/unread/all, delete/clear, bounded undo; notification deletion preserves operational history |

## Reproduction

Run from an installed source checkout. The backend test fixtures create temporary isolated storage; do not point them at an operational database.

```bash
.venv/bin/python -m pytest tests/test_operational_workflow_audit.py tests/test_final_ecosystem.py tests/test_camera_access.py tests/test_ecosystem_completion.py -q
.venv/bin/python -m pytest tests -q
node --test tests/*.test.cjs tests/*.test.mjs
python3 scripts/check-contract-freeze.py
npm run typecheck
```

Use `tests` as the explicit pytest target. The independent camera publisher reference has its own test command and dependency scope; it must not accidentally be collected as an installed application package.

## Limits

Generated test images and protocol fixtures are labelled by their isolated setup. They are not a measure of AI precision, inference throughput, real camera FPS, LiDAR calibration, localization accuracy or successful transport. Responsive browser coverage does not establish universal device compatibility. The owner's completed Jetson integration is preserved; its active network and hardware services are not modified by this workflow audit.

## Subsequent mapping/navigation extension

The subsequent complete regression passed 654 tests; 318 responsive cases and 32 focused mapping/navigation browser checks passed. See [MISSION_MANAGEMENT_RESULTS.md](MISSION_MANAGEMENT_RESULTS.md) and `verification/mapping-navigation/`. The active service remains unchanged for ongoing Jetson restoration.
