# Manager test results — 19 December 2026

## Executed automated checks

- TypeScript strict typecheck: passed (`npx tsc --noEmit`). Manager production build: passed (`npm run build --workspace manager-app`). Resident build was deliberately not rerun.
- Python suite: **142 passed**; see `verification/manager-production-pytest.txt`.
- Node suite: 26 passed; includes preserved resident draft behavior and existing map route/projection behavior. See `verification/manager-production-node-tests.txt`.
- Production-specific tests cover independent service states/clean storage; marker and simulated-record rejection; resident and cross-property access; private notes/assignment/deadline validation; safe PGM/YAML import; protected map output; configured zones/docks; pending-map-replacement guard; null equipment metrics; non-executing mission requests; unsupported cleaning; pending invitation records; configuration-only URLs; genuine PDF/CSV/filtering; timezone-aware SLA comparison; and resident account access boundaries.
- Contract tests verify runtime/exported schema agreement, publisher payload compatibility, optional actual boxes with bounds checks, and a service-supplied class manifest without assumed model classes.

## Browser coverage

Used the actual same-origin built application, not a mockup. Production service: port 8790 and clean storage. All operations creating/updating records used the separate explicitly synthetic QA database under a temporary `reinspect-manager-browser-qa-*` directory on port 8791.

| Check | Result / evidence |
|---|---|
| All 13 navigation pages | Opened, inspected and captured; no error alerts. `manager-production-pages.json` |
| Six desktop dimensions | 1280×720, 1366×768, 1440×900, 1536×864, 1920×1080, 2560×1440; both themes and both pin states: 312 final checks, no page/nav overflow or undersized nav targets. `manager-production-layout.json` |
| Mobile/tablet | 360×780, 390×844, 768×1024, 1024×768 across all 13 pages: 52 checks, no page overflow/error alerts. `manager-production-responsive.json` |
| Sidebar geometry | Measured 71.997px collapsed and 255.990px expanded under fractional browser scaling; targets 43.993px, equivalent to CSS 72/256/44px; icon center 35.990px vs sidebar center 35.998px; scrollbar remains outside target |
| Pin persistence | Expanded state survived page reload |
| Settings | All 11 sections opened, no alerts/overflow. `manager-production-settings.json` |
| Workflow UI | 25 recorded checks passed: pagination, search, table/Kanban, assignment/private notes, deadline/SLA save, repair submission, occupancy import/layers/zoom, charging station, offline equipment registration, mission request/cancel, property/configuration save, pending invitation, resident history, technician profile, complaint resident update, PDF/CSV downloads, overlay, evidence slider, explicit final closure and keyboard/global search. `manager-production-workflows.json` |
| Evidence fidelity | Boxes follow original-image aspect ratio; supplied fixture boxes display with labels and nullable confidence. The image pair is visibly marked synthetic QA |
| Errors/loading/disconnected | Initial loading observed; disconnected/empty states captured; connection failure displayed a recoverable error/retry state during isolated service restart |
| Permission enforcement | API tests verify manager/resident/property boundaries, manager-only notes and disabled physical/development controls |

A final audit found an earlier desktop run had applied overrides to the other open test tab; those results were discarded. The desktop run was repeated with explicit actual-width/height assertions: all 312 final cases reached the requested size and passed.

The browser host applies fractional scaling (observed DPR approximately 0.9); viewport overrides were calibrated using measured `innerWidth/innerHeight` to reach the listed CSS dimensions. **Native browser zoom at 80%, 100%, 125% and 150% was not verified.** The available browser controls expose viewport sizing, not native zoom, and Ctrl+0 did not change it. Do not describe these viewport checks as native zoom testing. Windows/macOS shortcut labels are implemented using the detected platform, but their physical keyboard behavior was not tested on those operating systems.

## Preservation and production checks

`manager-production-preservation.json`: all 28 resident source/dist hashes unchanged; existing manager password hashes retained; original development business record counts unchanged; clean production has zero business/fixture records. UI mutations are isolated QA only. The reference integrity verification is retained and refreshed for the handoff. Production hardware connection/dispatch flags remain false. No robot, serial port, velocity command, navigation process or Jetson service was used.

## Screenshots and visual review

Before: `screenshots/manager-production/before/` (13 prior audited development captures). After: `screenshots/manager-production/after/` (13 light/collapsed, 13 dark/expanded plus responsive examples). Test workflows: `isolated-qa/`, never actual hardware evidence. Final visual review checks navigation, spacing, typography, tables, empty states, forms/dialogs and responsive layouts; corrected scrollbar/centering/date/overlay issues are described in the audit.

## Not validated

Live AMR/camera/AI performance, genuine model classes/accuracy, calibration, inference/depth latency, hardware temperatures/voltage/network/resource measurements, physical cleaning, real-time travelled paths, production event ingestion, invitation delivery/acceptance, technician self-service, automatic retention, remote TLS deployment and native browser zoom. These are explicit remaining work, not passing tests.

## Independent installation

The source ZIP was extracted into a new temporary directory. After restoring script execute permissions as documented, `setup.sh` installed its own locked Python/npm dependencies, typechecked, built both frontends/PWA, applied all three migrations and generated fresh private local credentials. `start-manager.sh` started a separate clean production manager on test port 8793. Authenticated snapshot reported zero robots, tickets, complaints, missions or observations, and execution disabled. Final manager/backend source was rebuilt and restarted in that installation after the last UI fixes. See `verification/manager-production-portable-install.json`. The temporary test service was stopped after verification.

Final reports use the recorded manager closure timestamp for resolution/SLA calculations, so later metadata edits do not change closure duration. A regression test covers this case. All 142 Python tests pass after the correction.


## Final integrated release update

The administrator extension preserves the existing manager workflows. The complete current backend regression suite passes306 tests, including the independent25-step multi-role ecosystem test. All four frontends build and TypeScript passes. Prior measured responsive cases are retained in verification/manager-responsive-cases.json and verification/resident-responsive-cases.json. Manager-published map integration was checked against the administrator's saved version; managers cannot edit administrator geometry or reactivate retired points. Genuine primary records were preserved through migration0010. See ADMIN_TEST_RESULTS.md and FINAL_MASTER_HANDOFF.md for actual scope, remaining native-browser-zoom/physical-device checks and archive portability results.
