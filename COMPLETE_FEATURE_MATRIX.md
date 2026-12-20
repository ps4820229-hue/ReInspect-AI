# Complete ReInspect feature matrix — ecosystem audit

This report supersedes earlier scope-limited feature reports. “Fully implemented and tested” means the stated software behavior passed its referenced tests; it never certifies hardware. The current consolidated run, browser evidence and remaining verification limits are in `END_TO_END_TEST_RESULTS.md` and `FINAL_REMAINING_ISSUES.md`.

Classification vocabulary: **Fully implemented and tested**, **Implemented but unverified**, **Frontend only**, **Backend only**, **Missing integration**, **Hardware dependent**, **Missing**, **Intentionally restricted**. Features may have different classifications at the software and physical boundaries.

## Route and action matrix

| Application / route | Features and persisted actions | Classification | Evidence / boundary |
|---|---|---|---|
| All four: sign in / sign out | Separate role bearer sessions, expiry, wrong-role rejection, property memberships; no cross-tab cookie fallback | Fully implemented and tested | Username, access integration and ecosystem regression suites |
| Admin `/overview` | Selected-property counts, configuration/map links, fleet availability | Fully implemented and tested | Administrator scope and responsive checks; counts reflect actual records |
| Admin `/configuration` | Property/timezone, building, floor, apartment, stable equipment registration; explicit existing-manager property assignment | Fully implemented and tested | `test_ecosystem_completion.py`; no automatic account/robot creation |
| Admin `/maps`: imports and placement | Validated PGM/YAML, occupied/unknown bounds, rotated origin, cell-centred stations/checkpoints, restricted polygon editor | Fully implemented and tested | Administrator geometry/lifecycle tests, browser import/save/reload checks |
| Admin `/maps`: version storage | Save dialog, description, generated revision, managed storage, validation before activation, rename, duplicate, download PGM/YAML/ZIP, archive, restore as a new revision, select active revision by validated publication | Fully implemented and tested | Storage roundtrip/failure, immutable-history and migration tests |
| Admin `/maps`: session preparation | Robot/building/floor selection, prepare/load/discard, capability-aware operation availability | Fully implemented and tested | Mapping session scope and lifecycle tests |
| Admin `/maps`: telemetry rendering | Data-driven occupancy/scan/heading/measured-footprint scene, transform/time/scope checks, fit/zoom/pan; follow only with valid pose | Fully implemented and tested | Pure recorded-envelope projection tests; live acquisition has a separate boundary |
| Admin `/maps`: start/finish/resume/initial pose | Adapter capability checks and explicit unavailable responses | Intentionally restricted | Every configured capability is false; no ROS or robot connection |
| Admin `/workflows` | Revision-bound ordered inspection/cleaning/material workflows, draft save and validation, revalidation after map change | Fully implemented and tested | Administrator workflow tests; saving never executes a mission |
| Admin `/queue` | Shared pending mission review records, physical action status | Fully implemented and tested | Workflow A; physical approve-and-dispatch remains restricted |
| Admin `/robots` | Canonical scoped inventory and historical health | Fully implemented and tested | Shared configuration/telemetry tests |
| Admin `/control`: authorisation and mock operation | Per-robot operator grant, commissioning requirement, exclusive session, hold-to-enable, keyboard/pointer controls, stop/release, bounded speed/command age, independent watchdogs, logout/expiry revocation | Fully implemented and tested | Control engine/API and keyboard reducer suites against memory-only controller |
| Admin `/control`: physical movement and emergency stop | Actual motors, physical stop circuit, real controller acknowledgement | Intentionally restricted / Hardware dependent | No command transport exists. Browser stop is never a physical emergency stop |
| Admin `/reports` | Scoped actual counts and audit JSON/CSV | Fully implemented and tested | Administrator export/scope regression |
| Admin `/users` | Read-only actual-role directory and property scope | Fully implemented and tested | Administrator scope tests; role escalation/impersonation unavailable |
| Admin `/notifications` | Own scoped inbox, unread count, read/unread, individual/bulk deletion, 30-second undo | Fully implemented and tested | Four-role inbox test and browser cross-dashboard arrival |
| Admin `/settings` | Independent revisioned metadata groups, keyboard tabs, policy validation | Fully implemented and tested | Administrator tests; stored retention/security planning values do not claim enforcement beyond existing authentication |
| Manager `/` | Actual operational metrics, action centre and component health | Fully implemented and tested | Manager/telemetry regressions, responsive inspection |
| Manager `/map` | Administrator publication appears without duplicate import, exact-revision restricted zones and checkpoints; legacy import retained for legacy maps | Fully implemented and tested | Workflow A, publication/zone tests; old geometry cannot overwrite published maps |
| Manager `/robots` | Stable equipment registration, selected real inventory, independent health components | Fully implemented and tested | Manager/telemetry and ecosystem tests |
| Manager `/missions`: new request | Inspection/reinspection request, Material transportation entry into shared delivery/scheduling form | Fully implemented and tested | Workflow A, browser selector/form, existing mission restrictions |
| Manager `/missions`: schedules | Once, bounded N, daily/weekly/selected weekdays/interval; property timezone; dates/working hours, preview, pause/resume/skip/cancel future | Fully implemented and tested | Shared scheduling tests, DST/time/overlap/backlog/map guards |
| Manager `/complaints` | Resident request ingestion, review/rejection/link, resident response, private-unit human handling | Fully implemented and tested | Mandatory ecosystem and resident workflow tests |
| Manager `/maintenance` | One canonical work order, technician assignment/reassignment, deadline/priority/instructions, worker progress/evidence, independent review and final closure | Fully implemented and tested | Workflow B, worker assignment/idempotency tests |
| Manager `/inspections` | Original event/evidence correlation, detection review and supplied bounding-box overlay | Fully implemented and tested | Inspection/verification contract suites; no second AI model |
| Manager `/verification` | Fresh independent evidence, insufficient/mismatched evidence rejection, human review, reopen and separate manager closure | Fully implemented and tested | Mandatory ecosystem, verification and worker tests |
| Manager `/cleaning` | Capability-aware planning and shared scheduling requests, actual recorded outcomes | Fully implemented and tested | Shared engine tests; measured physical cleaning is hardware dependent |
| Manager `/deliveries` | Ordered setup checklist and direct configuration links; catalogue, stations, cargo records, approval/preparation/packing/loading/receipt/discrepancy, metrics | Fully implemented and tested | Delivery and schedule suites; no fabricated prerequisites |
| Manager `/deliveries`: repeated/multi-stop/return | Distinct cargo record for every leg and occurrence, fresh confirmations each trip, failure pause, future cancellation preserving history/current journey | Fully implemented and tested | Workflow C/D, five loading plus five receipt confirmations |
| Manager `/residents` | Invitations/contact verification/approval, apartment-assignment queue and verification record, community updates and own-recipient messaging | Fully implemented and tested | Membership/access/ecosystem tests; no silent apartment assignment |
| Manager `/technicians` | Canonical worker/technician binding, invitation/approval, assignment history and availability | Fully implemented and tested | Worker lifecycle/access suites |
| Manager `/reports` | Scoped real-data exports, date/building/floor/category filters and delivery metrics | Fully implemented and tested | Manager report/scope tests |
| Manager `/notifications` | Shared operational inbox, unread badge, related workspace links, read/delete/undo | Fully implemented and tested | Four-role inbox and browser arrival/delete/undo |
| Manager `/settings` | Property hierarchy/timezone/policy/account settings, sessions, source-aware connections and audit | Fully implemented and tested | Settings/access suites; connection metadata never opens a transport |
| Resident `/` | Own requests/announcements/contact and explicit membership-completion request | Fully implemented and tested | Browser Tamil request reaches manager; membership tests |
| Resident `/report` | Shared-area report without unit, private request only after valid unit assignment, own photographs, account-bound draft/idempotency | Fully implemented and tested | Corrupt/cross-property-unit rejection and request suites |
| Resident `/requests`, `/requests/:id` | Own progress/evidence/timeline/messages, permitted edit/withdraw/reopen/feedback | Fully implemented and tested | Workflow B and mandatory 25-step regression |
| Resident `/notifications` | Own notifications, read/unread/delete/clear/undo, request link | Fully implemented and tested | Existing resident tests and four-role inbox regression |
| Resident `/profile`, `/join`, `/recover` | Profile/preferences/Tamil, verified invitation workflow, pending state, provider-aware recovery | Fully implemented and tested | Access/profile tests; actual SMTP/SMS delivery is a separate dependency |
| Worker `/` | Assigned work, availability, supplies link and real updates | Fully implemented and tested | Worker/ecosystem suites |
| Worker `/tasks`, `/tasks/:id` | Own accept/decline/start/progress/pause/resume, before/after evidence, repair submission, support/history, offline text drafts | Fully implemented and tested | Workflow B and worker optimistic/idempotency/access suites |
| Worker `/supplies` | Empty-page request action, independent replenishment or work-order link, approved catalogue/quantity/purpose/location/urgency, approval/tracking, receipt and discrepancy, unused material return | Fully implemented and tested | Independent request creates no complaint/assignment; delivery suites |
| Worker `/history` | Own previous assignments/evidence, preserved completed maintenance | Fully implemented and tested | Worker scope/history tests |
| Worker `/notifications` | Own material/assignment/workflow notifications and delete/undo | Fully implemented and tested | Four-role inbox and worker tests |
| Worker `/profile`, `/join`, `/recover` | Contact-verified/manager-approved membership, preferences/Tamil and provider-aware recovery | Fully implemented and tested | Worker access/registration suites |

## Explicit integration classifications

| Boundary | Classification | Exact scope |
|---|---|---|
| Live camera preview cards | Frontend only / Missing integration | Truthful unavailable panels; no authenticated video stream has been connected |
| Device-health publisher provisioning and isolated fixture commissioning | Backend only | Explicit CLI/API tested; not an automatic hardware setup wizard |
| ROS map/scan/odom/TF acquisition and transform proof | Missing integration / Hardware dependent | Typed contracts and defensive renderer implemented; actual transport/topic discovery unverified |
| Actual Jetson/Arduino physical controller and physical emergency-stop reporting | Hardware dependent | Codex 1 responsibility; unresolved communication fault remains blocking |
| Native browser zoom 125/150/200%, installed mobile OS behavior, actual SMTP delivery | Implemented but unverified | Responsive viewport and application map zoom tests are distinct; no native zoom claim |
| SMS provider | Missing | No SMS sender implemented; independent manager verification remains explicit |
| Physical dispatch, velocity publishing, serial/firmware/Jetson service changes | Intentionally restricted | Permanently disabled in this artifact |

`verification/ecosystem/frontend-controls.json` inventories every source route/link/button/form/input (including retained inactive legacy components). `api-endpoints.json` lists every mounted API with dependencies; `database-relationships.json` lists every model relationship. These inventories do **not** equate handler presence with completion. Preserved legacy managers are source references, not extra mounted production dashboards.
