# Material delivery test results

Targeted backend verification uses disposable SQLite test storage, isolated accounts, HTTP TestClient requests and explicit internal mock fleet events. No physical services, serial ports, ROS motion or robot navigation were invoked.

## Recorded results

- The initial seven cases in `tests/test_delivery.py` passed in the coordinating task before the independent review.
- Eleven independent regression cases in `tests/test_delivery_audit.py` passed after the review fixes: **11 passed**, 11.10 seconds, with one existing Starlette/AnyIO deprecation warning.
- The initial independent run passed ten cases and hit the process-local invitation limiter in the eleventh due to repeated fixture onboarding. Importing the existing per-case limiter/SMTP reset fixture corrected test isolation; the full eleven-case rerun passed. The limiter was not weakened in application code.
- Frontend TypeScript validation passed after the manager delivery page, configuration forms, report metrics and support-view integration were added.

The two files provide eighteen targeted cases, including parametrised audit cases. A subsequent combined/full-suite run may be recorded in the final audit; the initial seven-case run and the eleven-case rerun are the specific executions established here.

## Coverage

| Area | Targeted evidence |
|---|---|
| One support request / one linked delivery | Stored record identity and scoped notifications |
| Role/owner separation | Worker/manager/resident endpoint checks; own recipient receipt |
| Payload and material restrictions | Hazardous material rejection, unknown capacity, unavailable robot, cross-floor block and boolean weight rejection |
| Stage ordering | Valid mocked journey; invalid arrival order rejected |
| Manual loading | Only assigned loader; explicit secured confirmation |
| Receipt | Authenticated intended recipient, duplicate receipt rejection, single-use code attempts/replacement and discrepancy handling |
| Manual exception | Independent attestation required; short handoff becomes `RETURN_REQUIRED` with no false completion metric |
| Hold safety | Preparation stages preserved; pending mission cannot be rebound or orphaned; fleet safety hold cannot be manager resumed/cancelled/manual-overwritten |
| Integration authority | Authenticated read-only publisher receives 403; delivery/mission remain unchanged |
| Event integrity | Duplicate replay deduplication, conflicting replay rejected and exception reasons required |
| History/metrics | Stored timestamps, linked work order and actual completed counts |

## Acceptance still requiring separate evidence

The manager delivery UI has source and typecheck verification. Actual browser coverage, mobile/desktop screenshots, long-language wrapping and final API integration must be recorded by the coordinating audit. This document does not promote source inspection or a successful typecheck into browser acceptance.

Hardware dispatch, physical payload/cargo commissioning, real loading sensors, elevator travel, live fleet safety resolution and physical recipient delivery were not tested and remain unavailable or hardware dependent. The HTTP fleet authority receiver deliberately remains blocked. Final whole-application test counts and package results belong in `FINAL_MASTER_HANDOFF.md` and the application audit reports.


## Final integrated regression update

The current final backend suite passes306tests, including the7delivery tests and14delivery audit cases, worker workflows and the independent25-step ecosystem test. The audit includes assigned-loader scope and passive inspection correlation/deduplication. All physical dispatch and live delivery ingestion remain disabled. Worker supplies/Task detail views were included in the392-case final worker responsive matrix; manager Deliveries was included in the392-case manager matrix. Actual physical loading, cargo sensors and transport are unverified. See WORKER_TEST_RESULTS.md and FINAL_MASTER_HANDOFF.md.
