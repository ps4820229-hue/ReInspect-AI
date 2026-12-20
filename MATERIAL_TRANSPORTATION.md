# Material transportation integration

The manager's New mission request now includes Material transportation. It opens the shared workflow form and existing Material deliveries records. The Material deliveries page also has a direct creation action, ordered setup checklist and schedule history. No parallel cargo state machine or fake maintenance complaint is created.

## Supported software flows

| Flow | Stored representation |
|---|---|
| Single / scheduled trip | One bounded occurrence, one existing Delivery linked to SupportRequest |
| Return trip | Additional ordered cargo leg to an explicit shared return checkpoint |
| Repeat N times | N occurrences of the whole station sequence, each with distinct delivery IDs |
| Daily / weekly / selected weekdays / intervals | Same bounded scheduler used for inspection and cleaning |
| Multi-stop | Ordered pickup/destination legs within one occurrence; intermediate stops require pickup and delivery permission |
| Task-linked supplies | SupportRequest references the worker's actual active assignment/ticket |
| Independent replenishment | Genuine SupportRequest with null assignment/ticket; existing approved technician identity retained |
| Return unused materials | New manager-reviewed request bound to the requesting recipient's completed delivery; cumulative return quantities cannot exceed the original received quantities |

The form records mission name, pickup, ordered destinations, optional return, material identities/quantities, robot, authorised loader and recipient, priority, property-local start/end dates, repeat/calendar rules, working hours, wait timeout, fixed pause-on-failure action and completion action. Long selected names are repeated in a wrapping confirmation summary. Calendar preview clears when fields change.

Material catalogue entries must be approved packaged supplies. Locations must be active mapped shared checkpoints with independently recorded commissioning and the appropriate pickup/delivery permissions. Cross-floor/elevator transport and private apartment delivery are unsupported. Every cargo leg uses the same explicitly chosen authorised loader and recipient; per-stop personnel rotation would require separately configured workflows.

## Trip lifecycle and confirmation

The existing lifecycle remains authoritative: requested → approved → preparing → ready for pickup → awaiting dispatch → travelling to pickup → awaiting loading → loaded → in transit → arrived → awaiting receipt → delivered. Existing holds, failures, cancellations, discrepancies and manual handoffs remain available in their authorised contexts.

Every repeated cargo trip starts unconfirmed. Preparation cannot proceed until the scheduled occurrence has been released and all preceding cargo legs have completed their own receipts. Packing verification is per trip. Only the assigned active loader can confirm actual loading. In-transit events are rejected before that loading confirmation. Only the assigned active recipient can confirm the receipt. Received quantities and discrepancy notes are retained. Missing/incorrect materials produce RETURN_REQUIRED and pause later repetition. No scheduled trip can use the audited-manual-handoff shortcut to inherit cargo confirmations.

Managers who are explicitly assigned recipients can confirm through the Material delivery detail form and `/api/v1/deliveries/{id}/receipt`. Workers use their existing delivery tracking and receipt screen. Receipt codes remain optional, expiring, delivery-bound and single-use. A logged-in assigned recipient may instead confirm directly. An unrelated manager is not permitted to impersonate the recipient.

Cancellation of future occurrences preserves completed deliveries and receipts. A current released occurrence may finish its own loading/receipt path while the schedule is `cancelling`; cancellation does not claim that a robot has stopped. Active fleet cancellation is a separate recorded request requiring future commissioned fleet acknowledgement.

## Worker supplies

The Supplies page always offers Request supplies, including its empty state. The request form loads the actual approved catalogue and authorised delivery locations, supports quantities, purpose, urgency, optional current assignment, independent replenishment and return of unused materials. Manager approval, request history, delivery tracking, authenticated receipt and discrepancy reporting use the same existing records.

No catalogue/location records are invented. If configuration is absent, the form explains what management must configure and prevents an invalid submission. Workers cannot approve, choose a robot, dispatch, access robot controls or read another worker's unrelated request. Return requests are ownership checked, idempotent and quantity bounded; cancelled/rejected returns do not consume the remaining return allowance.

## Guided setup

The API and UI present these ten prerequisites in order, with links to the relevant real configuration screen:

1. Property information → manager settings.
2. Building/floor → administrator configuration.
3. Equipment inventory → manager Robots.
4. Imported/published current map → administrator Maps.
5. Mapped shared stations/checkpoints → administrator Maps.
6. Authorised delivery locations → manager delivery Locations.
7. Approved material catalogue → manager Materials catalogue.
8. Verified cargo assessment → manager Cargo capabilities.
9. Authorised personnel → manager Technicians.
10. Current-map validated delivery workflow → administrator Workflows.

Administrator links require an administrator sign-in. Reading the checklist writes no records. Inventory registration has no assumed battery, pose or hardware connection. An attested cargo registry entry can declare the software `material_delivery` capability, with `physical_verified=False`; it cannot grant physical execution authority. Withdrawing that declaration invalidates its physical verification flag. Real physical commissioning remains a separate hardware integration responsibility.

## API and data compatibility

Migration `c126d1900012` makes only SupportRequest's `assignment_id`, `ticket_id` and `technician_id` nullable, preserving their foreign keys and all existing values. This represents independent replenishment and manager-created transportation without manufacturing work orders. Existing task-linked support, delivery events, missions, notifications and receipts retain their identities. Reporting excludes null ticket IDs from linked-work-order counts, and independent requests never send progress to unrelated residents.

| Endpoint | Authorisation / purpose |
|---|---|
| `GET /api/v1/worker/supplies/options` | Worker; actual approved catalogue + authorised locations for own property |
| `POST /api/v1/worker/supplies` | Worker; idempotent task-linked, replenishment or unused-material return request |
| `GET /api/v1/worker/deliveries` | Requesting recipient or assigned loader, scoped records only |
| `GET /api/v1/manager/material-deliveries` | Manager; existing authoritative delivery state and eligibility |
| `GET /api/v1/manager/material-deliveries/prerequisites` | Manager; read-only ordered setup status |
| `PUT /api/v1/manager/material-deliveries/{id}/plan` | Manager; optimistic revision and per-trip quantities/packing; scheduled route/robot/personnel immutable |
| `POST /api/v1/deliveries/{id}/loading` | Assigned manager/worker loader only |
| `POST /api/v1/deliveries/{id}/receipt` | Assigned manager/worker recipient only |
| `POST /api/v1/worker/deliveries/{id}/receipt` | Existing worker-compatible receipt path, same ownership rules |
| `POST /api/v1/manager/workflow-schedules` | Manager; shared finite transportation/inspection/cleaning schedule |
| `POST /api/v1/integrations/delivery-events` | Always 403 here: physical fleet authority is not commissioned |

The generated OpenAPI and `supplies-request`, `workflow-schedule`, and `delivery-fleet-event` JSON schemas define exact inputs. Existing material delivery planning and decision APIs remain backward compatible.

## Codex 1 event boundary

Future commissioned delivery events carry `event_id` (8–100 chars), delivery/mission/robot IDs, RFC3339 timezone-aware `timestamp`, status and optional reason. Supported event statuses are TRAVELLING_TO_PICKUP, AWAITING_LOADING, IN_TRANSIT, ARRIVED, AWAITING_RECEIPT, FAILED, ON_HOLD and RETURN_REQUIRED. Exception statuses require a reason. Scope and all three IDs must match. The capture instant must be no more than 60 seconds old or 5 seconds in the future, and must advance monotonically by actual instant across UTC offsets. Duplicate event IDs are accepted only for identical payloads; conflicting reuse returns 409. A loading event does not confirm cargo: only the assigned loader may do that. A fleet arrival does not confirm receipt: only the assigned recipient may do that.

`apply_fleet_event` is an internal transition validator exercised with `isolated_mock` authority in temporary test storage. It does not open a socket or contact equipment. The public integration endpoint remains disabled regardless of telemetry or stored capability declarations. Codex 1 must provide an independently reviewed commissioning/authority design before any physical receiver is enabled in a separate deployment. Read-only health telemetry, browser actions, schedule release, cargo assessment and ordinary login tokens cannot create that authority.

## Test evidence and limits

The isolated suite executes five distinct complete cargo trips with five loading confirmations and five receipts; rejects movement-state progression without that trip's load; pauses future repetition on failure or receipt/loading timeout; retains completed history when future trips are cancelled; and completes an already current trip after future cancellation. Additional tests cover independent supplies without new complaints/assignments, return quantities/ownership, idempotency, scope, multi-stop/return distinctions, immutable reviewed identities, due-time approval and actual timestamp ordering. The pre-existing delivery regressions are retained. Consolidated results record the final executed count. These are software integration tests; no physical robot, serial port, navigation goal, ROS topic or cargo mechanism was operated.
