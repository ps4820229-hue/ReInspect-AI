# Ecosystem end-to-end test results — 20 December 2026

This is the current consolidated report. Earlier scope-limited reports remain historical. Tests use disposable storage and no physical transport. No physical robot, serial port, ROS control service, camera acquisition process, firmware or Jetson service was operated.

## Executed checks

| Check | Actual result | Evidence |
|---|---|---|
| Complete backend regression | **367 passed**, one existing Starlette/AnyIO deprecation warning;216.23seconds | `.runtime-final-qa/ecosystem-final-tests.txt`; sanitized summary under `verification/ecosystem/` |
| Complete JavaScript tests | **49 passed**, zero failures | `.runtime-final-qa/ecosystem-js-final.txt` |
| TypeScript | Passed | `npm run typecheck` |
| Four frontend production builds | Passed; final release builds verified separately | Administrator, manager, resident and worker Vite builds |
| Responsive browser matrix | **312 passed**, no page overflow, no visible sub16px form fields, no rendered error alerts | `verification/ecosystem/responsive-cases.json` |
| Migration preservation | Disposable copies upgraded to0012; original rows retained, no FK errors | `primary-migration.json`, `development-migration.json` |
| Map lineage migration | **2 passed**; fresh real FK/index and0010 historical-data upgrade | `tests/test_mapping_migration.py` |

The responsive matrix covers320×740,768×1024 and1366×768 in light/dark:11administrator routes×3sizes×2themes=66;15manager routes×3×2=90;6resident views×3×2themes×2languages=72;7worker views×3×2×2=84. Resident/worker checks include English and Tamil, long property/building/person data and actual existing request/task details. Viewport dimensions and theme are recorded in every case. Map save, transportation and independent replenishment dialogs also received visual inspection. This is not a claim that all conceivable button/state combinations received browser automation.

## Required workflows A–G

| Workflow | Executed behavior | Result / boundary |
|---|---|---|
| A | Administrator creates property/building/floor and shared robot inventory; assigns existing manager; imports/saves/publishes map; manager snapshot sees same revision without import; creates inspection request; administrator sees review record | Passed via `test_workflow_a_published_map_to_manager_inspection_request`; request stays PENDING_APPROVAL and physical approval returns403 |
| B | Resident contact/invitation approval; complaint; manager review and worker assignment; worker accepts/starts/submits photographs; resident sees progress; independent manager evidence review and separate final closure/reopen; notification/history correlation | Passed via existing mandatory25-step HTTP ecosystem and worker/resident suites, using independent authenticated clients |
| C | Task-linked and independent supplies; manager approval/preparation; separate loader confirmation; isolated fleet transition service; authenticated recipient receipt; linked work-order/resident progress | Passed via delivery/scheduling suites; fixture authority is internal memory-only. Public hardware delivery-event ingress remains403 |
| D | Five distinct cargo deliveries for five occurrences; each waits for its own loading and receipt; previous confirmation cannot satisfy next; failed second trip pauses later trips; future cancellation preserves completed receipt; current loading trip can finish after future cancellation | Passed; tests assert five separate manual_loading events and five separate recipient_receipt events. No motion transport |
| E | Exclusive operator ownership, explicit grants/fixture commissioning, hold-to-enable, stale sequence/time/fence rejection, speed limits, release/focus/visibility/offline input handling, independent server/controller deadlines, auth logout/expiry/revocation, autonomous exclusion and process ownership | **30 backend +7keyboard/pointer reducer checks passed** as part of totals. Browser confirms production inventory cannot acquire controls. Real physical stop/braking and full interactive browser event timing are unverified |
| F | Save/reload metadata and points, PNG display, canonical PGM/YAML/ZIP export/import, archive, immutable restore-as-new, exact origin/resolution/cell-centre consistency, restricted polygon persistence and historical mission revisions, storage-failure rollback | Passed in administrator/lifecycle tests; browser saved a draft, reloaded, downloaded archive and independently checked its saved description/fourpoints/origin. `browser-map-save-download.json` records evidence |
| G | Wrong role cannot enter administrator/control/scheduling routes; other-property membership/robot/map/delivery/notification IDs cannot access records; worker cannot verify/close or dispatch; resident cannot enter private-unit robot navigation | Passed across access, worker, delivery, control and ecosystem tests |

## Additional browser and logic checks

- New mission contains Material transportation and opens the shared typed workflow form. Repeat N shows a separate occurrence count rather than duplicate station selection.
- Independent replenishment is the worker request form's default; linking a task is optional. Missing catalogue/locations produce truthful empty choices and disabled submission, not fabricated prerequisites.
- A Tamil resident apartment-completion request appeared in the manager's own inbox. Browser deletion then Undo restored that notification. API tests exercise read/unread, individual/bulk soft deletion and30-second undo for all four roles without removing complaints/history.
- Save Map shows property/building/floor, description, generated revision, managed destination, save-new and validate/activate controls. Reloaded description matched the downloaded revision bundle, along with four station/checkpoint records and origin[-12,9,-0.58].
- Operator/default mapping pages show unavailable pose/scan and unknown physical emergency-stop/frame status. Actual acquisition/start/finish/resume/initial-pose controls remain disabled. No fake LiDAR/pose was rendered.
- Independent code review corrected asymmetric schedule reservations, due-time planning, extreme-date overflow, offset-aware timestamp ordering, source-version FK mismatch and cancelling-future/current-trip behavior before the final run.

## Limits

The tests establish software behavior with isolated data. Real ROS topics/types/QoS/TF, live video/map/pose ingress, Arduino/controller watchdogs, physical emergency-stop behavior, actual navigation/cleaning/cargo mechanics and Codex1 interoperability remain unverified and disabled. Native browser125/150/200% zoom, actual-phone PWA installation, SMTP provider delivery and SMS support are not established by these results. See `FINAL_REMAINING_ISSUES.md`.

Package extraction/startup and live local upgrade verification are recorded in `verification/ecosystem/` after release preparation. No credentials or private runtime database are shipped.

## Fresh package and local upgrade results

The extracted candidate installed a **new Python virtual environment and pinned dependencies**, ran **npm ci**, typechecked and rebuilt all four applications, migrated fresh storage to0012 and started on8798. **28 HTTP/asset checks passed**, including real administrator provisioning/sign-in, manager sign-in, all four app shells/assets, disconnected mapping/control, scope rejection and schedule/setup APIs. **61 focused regressions passed** from that independent installation. All325 runtime source/build files matched the delivered workspace exactly; later changes were documentation/evidence only.

The actual primary and development runtimes were backed up privately, migrated to0012 and restarted separately. **33 live HTTP/asset/login checks passed**. All41 pre-upgrade primary rows across46 existing tables were preserved; development operational/account records were also retained (pre-existing simulator cache tables excluded from exact runtime comparison). Actual lineage FK and relational integrity passed. No QA records were inserted into the primary property. Primary resident/worker contact/approval states were preserved. Temporary8797/8798 test services were stopped after verification.
