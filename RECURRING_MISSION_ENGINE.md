# Shared recurring workflow requests

The existing inspection, cleaning and material-delivery records share one request scheduler in `backend/app/scheduling.py`. It has no hardware client and cannot approve, start or dispatch a robot. An occurrence creates an inspection/cleaning `Mission` with `PENDING_APPROVAL`, or releases the corresponding existing `SupportRequest`/`Delivery` records for manager review. Physical execution remains disabled.

## Persistence and identity

Migration `c126d1900012` follows the mapping migration `c126d1900011`. `workflow_schedules` stores the property, floor, robot, immutable map identity/revision, timezone, recurrence and request template. `workflow_occurrences` stores a unique `(schedule_id, ordinal)`, planned UTC instant, status and existing mission/delivery IDs. The user-scoped idempotency key identifies schedule creation; a changed payload under the same key returns HTTP 409. A database claim and deterministic mission ID prevent duplicate occurrence requests across repeated timer runs.

Material trips are preallocated as separate SupportRequest + Delivery pairs, not a second delivery system. Each occurrence contains the ordered cargo legs for one complete workflow. For example, five repetitions of pickup → destination create five distinct deliveries. Two repetitions of pickup → A → B → return create two occurrences with three distinct cargo legs each. Each leg needs its own loading and receipt; no confirmation carries into the next leg or repetition.

## Calendar and bounds

Supported rules: once, a defined repeat count, daily, weekly, selected weekdays, and minute intervals. All schedules are finite: 1–100 occurrences, intervals 5–525600 minutes, dates in years 2000–2100, and an end/horizon no more than 732 days after start. Working hours must form a same-day interval; overnight hours need separate schedules. Weekdays are unique strict integers, Monday 0 through Sunday 6. Once requires count 1. A provided end date may reduce the number of occurrences below the count.

The timezone is copied from the property's IANA `time_zone`, then legacy `timezone`, with the same Asia/Kolkata fallback as property settings. The form displays and interprets dates in that property timezone. Daily/weekday rules preserve local wall time across daylight-saving changes. Nonexistent wall times are skipped; an ambiguous wall time occurs once using the first fold. Interval rules use elapsed minutes. UTC instants and property-local previews are returned together. Property timezone changes do not silently reinterpret existing schedules; create a new reviewed schedule.

## Review and safety rules

- Preview and save both validate scoped mapped shared checkpoints, the current canonical occupancy map, floor, declared enabled robot capability, and material/personnel configuration. Preview does not reserve equipment; save rechecks reservation conflicts.
- Reservation overlap compares both schedules' full configured waiting windows, including asymmetric windows. Adjacent nonoverlapping windows are allowed. A queued/running mission blocks release. Overruns retain their recorded state; subsequent work remains blocked.
- Releasing an occurrence rechecks map identity/revision and checkpoint/capability availability. A changed map pauses the schedule; old missions retain their original references. Schedule routes, assigned robot and loader cannot be silently rewritten through a trip's plan editor.
- A later occurrence cannot be released until its predecessor finishes, is explicitly skipped, or is cancelled before starting. Every preceding cargo leg must be delivered with its own receipt before the next leg can be prepared.
- Failure, rejection, discrepancy, safety hold or loading/receipt confirmation timeout pauses future repetition. Failed occurrences cannot be resumed into automatic repetition: an authorised operator must resolve them and create a new reviewed request where needed. The only supported failure action is pause.
- The configured timeout is also the occurrence start window. An expired start is explicitly skipped. At most one due occurrence per schedule is released per pass; older missed occurrences are recorded as skipped rather than replayed as a restart burst.
- Completion can wait for the next occurrence or pause for review. Pause/resume, skip-next and cancel-future are audited with a required reason and optimistic revision.
- Cancel-future cancels waiting occurrences and unstarted deliveries only. If a current occurrence has already been released, the schedule enters `cancelling` and that occurrence retains its individual loading/receipt path. Once it finishes, the schedule becomes `cancelled`. Completed receipts/history and failed trips are preserved. Cancelling a schedule never issues a fleet stop or alters an active physical journey.

The 30-second background service only evaluates database requests. `POST /process-due` evaluates the same server clock on demand; callers cannot supply a test clock. Internal clock injection is used only by isolated tests. Current inventory declarations and recorded cargo assessments do not provide physical commissioning authority.

## API

All paths below are under `/api/v1/manager/workflow-schedules`, require a manager bearer session and active property membership, and reject residents/workers. Cross-property IDs return 404.

| Method/path | Effect |
|---|---|
| `POST /preview` | Validated calendar preview, no writes/reservation |
| `POST /` (empty suffix) | Persist bounded schedule and stable occurrence records; idempotent key required |
| `GET ?property_id=…` | Scoped schedules, exact IDs, occurrence states and next ten waiting slots |
| `POST /{id}/control` | `{revision, action: pause\|resume\|skip_next\|cancel_future, reason}` |
| `POST /process-due?property_id=…` | Release eligible review requests using server time; no approval/dispatch |

`ScheduleInput` is the executable OpenAPI contract. It includes `name`, `kind` (`inspection`, `cleaning`, `material_delivery`), property/floor/robot, ordered checkpoint IDs, priority, recurrence, waiting timeout, fixed pause-on-failure policy, completion action, idempotency key and typed optional transportation details. See generated `shared/contracts/workflow-schedule.schema.json` and the current OpenAPI document. No automatic approval policy is enabled in this distribution.

## Verification and remaining dependencies

`tests/test_workflow_scheduling.py` tests five separately confirmed trips, failure/cancellation isolation, no duplicate creation/release, independent replenishment, property/role scope, calendar bounds, asymmetric reservations, stale maps, daylight saving, ordered multi-stop/return legs, pause/resume/skip, loading timeout, due-time approvals, timestamp-offset order and current-trip completion after future cancellation. See final consolidated results for the executed count. All fixtures use temporary storage and an in-memory-only fleet authority. Actual ROS events, physical commissioning, cargo hardware, physical routes, service clock synchronisation and hardware operation remain unverified and disabled.
