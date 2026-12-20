# Functional test results — 19 December 2026

The redesigned application passed its local automated workflow suites and an actual manager/resident browser flagship workflow. All execution used simulation/local fixtures; physical robot communication remained disabled.

| Verification | Result | Evidence |
| --- | --- | --- |
| Backend/application suite | **125 passed**, no failures/errors, 45.59 seconds | `docs/backend-pytest-results.xml`, `docs/BACKEND_QA.md` |
| Resident draft/idempotency regression | **12 passed** | `tests/resident-draft.test.cjs`; executed with Node's test runner |
| Live-route geometry regression | **14 passed** | `verification/map-route-progress-test.tap` |
| Independent staged installation | **30 checks passed** | `verification/portable-install.json` |
| Actual ZIP extraction and installation | **512 file hashes verified; 32 checks and 26 Node regressions passed** | `verification/archive-install.json`, `PORTABILITY_TEST.md` |
| Browser resident/manager flagship | **Passed eight lifecycle milestones and keyboard focus-wrap check** | `verification/browser-workflow-results.json` |
| TypeScript and production builds | Passed after the latest UI refinements | `npm run typecheck`, `npm run build`; final visual scope reported separately |
| Original reference preservation | **3/3 original ZIP hashes match** | `verification/reference-integrity.json` |

## Browser workflow after redesign

The browser run used fictional request **RQ-49A6F1** and work order **TK-8A49AE**. These are shortened demonstration references, not personal resident records or credentials.

1. The resident submitted a corridor report. An edited legacy draft was migrated successfully and the request list updated.
2. The manager reviewed the complaint and created the first inspection as a pending intent; the associated mission was **MS-F14C3E**.
3. The approved simulated inspection completed and produced inspection records.
4. The manager recorded repair work and approved the first reinspection.
5. With the obstruction still present, the first reinspection returned the work order to **REOPENED**.
6. The fictional obstacle was changed to absent; follow-up repair and a second approved reinspection completed.
7. Fresh evidence supported resolution, and the manager explicitly confirmed **CLOSED**.
8. The resident saw the final resolution and submitted feedback.

`DEMO_GUIDE.md` provides the 17-step user-facing reproduction. The JSON records eight browser-observed workflow milestones and a keyboard focus-wrap check; it does not claim a separate test case for every sentence in the guide. No final responsive-layout count is asserted here; see `VISUAL_QA_REPORT.md` for the completed viewport/theme assessment.

## Automated functional scope

Backend cases cover the complete complaint→inspection→repair→failed verification→reopening→fresh verification→manager closure path; notification/record persistence; resident ownership/redaction; denied mission creation/approval/cancellation; mandatory verification; stale revisions; idempotent reports/events; contract consistency; protected evidence; failure/reconnection behavior; recorded replay; schedule/priority policies; sessions/passwords; reports and confirmed reset. Empty-database migrations and separate-process persistence are tested. Missing/weak confidence, visibility/calibration gaps, changed viewpoint/source and reused captures cannot directly support resolution.

The Node regression suite exercises the actual pure helpers extracted from resident source: legacy-draft migration, payload-bound idempotency keys, unchanged retries, changes to property/category/checkpoint/description/evidence, stable uploaded evidence references and backend-compatible description trimming. It does not launch a browser.

## Independent runnable-package evidence

A fresh random staging directory was populated using the release file selection, without copying `node_modules`, virtual environments, runtime/database files or symlinks. `./scripts/setup.sh` succeeded with a new venv and `npm ci`; configured package indexes/caches were permitted. On independent loopback port 8793, checks verified both production frontends, JavaScript/fonts, PWA manifest, generated contracts, fresh role credentials, complaint privacy, resident dispatch denial, explicit manager approval, completed simulated inspection and observation creation. Both migrations reached head `682c20170544`. The copied stop/start scripts worked, complaint/completed mission persisted across restart, and the original service remained available.

The first phase tested a fresh **source-selection install**. A subsequent actual ZIP extraction verified all 512 candidate manifest hashes, completed fresh setup and passed 32 install/workflow/consistency checks plus all 26 Node tests. It caught a stale prebuilt resident bundle, which was rebuilt without changing source. Both frontend outputs and all 141 runtime/source/build files match the independently exercised install. The final repack adds reports/screenshots and corrected build output; its code/build hashes are checked against that tested manifest. See `verification/archive-install.json` and `PORTABILITY_TEST.md`. First installation still needs package registries or populated caches; credentials, tokens and temporary locations are excluded.

One backend warning remains: Starlette references AnyIO's deprecated `BlockingPortal` alias. It did not fail assertions. No physical fleet, AI model quality, measured cleaning coverage, production load or internet-facing deployment was tested. Read `KNOWN_LIMITATIONS.md` alongside these results.
