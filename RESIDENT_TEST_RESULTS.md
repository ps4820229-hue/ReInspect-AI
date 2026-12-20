# Resident test results

All automated mutations used disposable storage. Existing genuine records were not used as test fixtures.

- Full Python regression suite: **182 passed**, including the existing manager/settings/inspection/verification contracts and 40 new resident access/workflow tests. A Starlette/AnyIO deprecation warning is informational.
- JavaScript tests: original **26 passed**; three additional extended-payload retry-key tests subsequently passed (29 total when both test files run).
- The bundled QR fallback decoder passed a synthetic QR image roundtrip. Browser draft text survived reload and explicit sign-out removed the saved draft.
- TypeScript check and manager/resident production builds passed. Vite reports the existing manager bundle-size advisory; it is not a build failure.
- Resident browser matrix: **180 cases passed**, with actual viewport dimensions verified. Five routes, nine sizes, light/dark and English/Tamil. No document horizontal overflow or clipped ellipsis was detected. Navigation remains equal-width and stable across routes for each language/device combination.
- Browser interactions passed: sign-in, long-name display, blank initial category/location, hierarchical multiline location selection, report submission/full receipt, private-unit binding, multiple-photo preview/removal/upload, request detail, bulk notification read/delete/undo, clear-all confirmation/cancel, appearance/language preferences, manager invitation generation, QR/code display, validation, account setup, pending contact state, manager contact attestation and approval, approved resident access.
- Backend tests cover invitation expiration/reuse/rotation/revocation, parallel redemption guards, rate limiting, contact/provider failures, mocked SMTP/recovery, deactivation/session revocation, resident isolation, maintenance stage guards, feedback/reopening/reconsideration, idempotent reporting, stale revisions, foreign evidence rejection, private-unit navigation rejection, independent human resolution, announcement scope, persistent inbox changes and undo expiry. No real SMTP message was sent.
- A fresh extracted source ZIP completed dependency setup, migration and builds without the original project. All **18** extracted-release HTTP checks passed, including both sign-ins, resident routes, PWA assets, fleet denial and disabled physical execution. See `verification/resident-portability.json`.
- Migration revision 0004 was exercised on consistent copies of the prior development and production databases. Foreign-key validation passed and existing memberships remained active. Both live local databases were consistently backed up, migrated, and compared row by row across every pre-existing column; all values were preserved and foreign-key checks passed. See `verification/resident-live-migration.json`.

Evidence: `verification/resident-browser-matrix.json`, `screenshots/resident-mobile/`, `tests/test_resident_access.py`, `tests/test_resident_workflows.py`, and `tests/resident-draft.test.cjs`.

Not claimed: physical Android/iOS installation, a real software keyboard, camera permission/capture, actual QR camera scan, external SMTP/SMS delivery, a radio-off browser network emulation, or physical AMR execution. Available browser automation does not expose radio/network throttling controls. Slow/failing requests use explicit UI errors/retry and local drafts; target-device low-connectivity acceptance remains required. No hardware was connected.


## Final integrated release update

The administrator extension preserves the existing resident workflows. The complete current backend regression suite passes306 tests, including the independent25-step multi-role ecosystem test. All four frontends build and TypeScript passes. Prior measured responsive cases are retained in verification/manager-responsive-cases.json and verification/resident-responsive-cases.json. Manager-published map integration was checked against the administrator's saved version; managers cannot edit administrator geometry or reactivate retired points. Genuine primary records were preserved through migration0010. See ADMIN_TEST_RESULTS.md and FINAL_MASTER_HANDOFF.md for actual scope, remaining native-browser-zoom/physical-device checks and archive portability results.
