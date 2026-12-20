> Final integration verification: 685 backend tests passed; the versioned camera compatibility refactor passed 47 focused tests and four final status checks; 66 JavaScript tests, 12 desktop tests, 318 responsive browser cases and 57 workflow browser checks passed. Focused totals overlap. Actual deployment checks passed for all 19 private recovered maps (40 checks) and four workspaces (25 checks), without publishing or assigning a map. Private assets are excluded from this submission. See [final test results](../FINAL_INTEGRATION_TEST_RESULTS.md) and [remaining dependencies](../FINAL_INTEGRATION_GAPS.md). No navigation or physical delivery acceptance is claimed.

> Latest application extension: see [mapping and navigation audit](../MAPPING_NAVIGATION_AUDIT.md) and [mission management validation](../MISSION_MANAGEMENT_RESULTS.md) for the current source, browser checks and integration boundaries. The milestones below remain dated historical records.

# Verified results and limits

**Newer receiving-side evidence:** [Live hardware observations](14_LIVE_HARDWARE_OBSERVATIONS.md) records the subsequent 20-minute physical-source telemetry/raw-scan window and brief browser decoding. The earlier milestone below remains historical; its statement that physical FPS had not been measured applies to that earlier checkpoint. Current acceptance limitations remain explicit.

Recorded milestone: Jetson integration v2, 20 December 2026. These are software verification results from isolated tests and documented application checks. They are historical evidence for that milestone; the current distribution must also pass its final release validation.

| Recorded check | Result | Meaning and limit |
| --- | --- | --- |
| Complete backend suite | 576 passed in 360.88 seconds | Functional regression evidence; execution time is not an API latency benchmark. |
| Encrypted-credential receiver utility | 20 additional tests passed | Disposable keys and established age tooling; no recipient hardware acceptance implied. |
| JavaScript tests | 59 passed | Client state, geometry and input helper checks, including stale-frame behavior. |
| Optional camera publisher | 14 passed | Includes software WebRTC with two viewers sharing one source; no physical camera measurements. |
| Responsive browser matrix | 318 cases across 40 routes | Documented role, viewport, language and theme coverage; does not mean every possible interaction or accessibility requirement was tested. |
| Typechecking and production builds | All four applications passed | Build-time compatibility at the recorded checkpoint. |
| Upgrade preservation | All rows in 49 existing tables preserved | Deterministic comparison during the recorded local upgrade, not a guarantee for every future environment. |
| Reversible v2 migration round-trip | Passed in isolated copied storage | New integration tables exercised through downgrade/re-upgrade; export their history before rollback. |
| Independent source extraction | Setup, build, migration and four entry routes passed | A clean installation with its own dependencies and empty isolated database. |

The browser matrix used three viewport widths, light/dark themes, and English/Tamil for resident and worker routes. Its route totals were administrator 12, manager 15, resident 6 and worker 7. The recorded checks found no page overflow, route alerts or visible text controls below 16 pixels in those cases.

## Not measured or certified

There is no claimed physical camera FPS or latency, AI precision/recall, localization error, navigation reliability, cargo capacity, battery endurance, field response-time improvement, customer adoption or financial return. Source timestamps are attributed publisher reports unless the relevant clock/frame checks establish a narrower software-qualified state. No passing test is a safety certification.

## Evidence in the complete repository

- `docs/JETSON_INTEGRATION_V2_TEST_RESULTS.md`
- `verification/jetson-v2/validation-summary.json`
- `verification/jetson-v2/responsive-cases.json`
- `docs/CAMERA_METADATA_V2_TEST_RESULTS.md`
- `docs/PASSIVE_AI_V2.md`
- `FINAL_UI_AUDIT.md` and `FINAL_WORKFLOW_TEST_RESULTS.md` for earlier recorded coverage.

Do not add these counts together as one suite: some focused runs overlap the complete backend run. Review the final release report for any newer test totals and packaging-specific checks.
