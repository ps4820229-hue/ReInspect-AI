# Material delivery API contract

All paths below are relative to `/api/v1`. Use the application's established bearer-session authentication. The server derives role and property permissions; request payloads cannot grant a role or property membership. Manager and worker records are independently scoped. The generated `shared/contracts/openapi.json` is the detailed machine-readable schema.

| Method / path | Permission and behaviour |
|---|---|
| `POST /worker/tasks/{assignment}/support` | Assigned worker; `kind=materials`, item list, reason, urgency, optional mapped shared destination, photograph/notes and idempotency key. Creates one linked delivery. |
| `GET /worker/deliveries` | Approved worker; their own material deliveries only. |
| `POST /worker/deliveries/{id}/withdraw` | Requesting worker; current `revision`, reason; only requested/approved stages. |
| `GET /manager/material-deliveries?property_id=…` | Authorised property manager; deliveries, catalogue, station and cargo records. |
| `PUT /manager/material-deliveries/{id}/plan` | Manager; current revision, approved items, pickup/destination checkpoint IDs, loader ID, optional robot/schedule, packing attestation and note. Existing mission binding cannot be overwritten. |
| `POST /manager/material-deliveries/{id}/decision` | Manager; revision, action and reason. Supports approval, rejection, preparation, readiness, scheduling, eligible cancellation/hold/resume and audited manual handoff/exception resolution. Physical dispatch always rejected. |
| `PUT /manager/material-catalogue/{id}` | Manager; property-bound material identity, unit, measured weight/dimensions, handling restrictions, independent verification record and explicit approval. |
| `PUT /manager/delivery-stations/{checkpoint}` | Manager; existing active mapped shared checkpoint, location use, pickup/delivery flags, restriction, commissioning record. |
| `PUT /manager/robots/{robot}/cargo` | Manager; measured capacity/dimensions, approved categories, attachment/containment commissioning, nullable load sensor, battery threshold and evidence record. |
| `POST /deliveries/{id}/loading` | Assigned approved loader only; current revision, actual loading note and secured attestation; valid only at `AWAITING_LOADING`. |
| `POST /worker/deliveries/{id}/receipt-code` | Requesting worker at `AWAITING_RECEIPT`; returns an eight-digit code shown once, expiry and updated revision. The server stores a hash bound to this delivery. |
| `POST /worker/deliveries/{id}/receipt` | Intended authenticated worker; revision, all received items in approved order, discrepancy, optional code. Authenticated recipient confirmation also works without a code. |
| `GET /manager/material-deliveries/metrics/summary?property_id=…` | Manager; actual property totals and recorded timestamp intervals. |
| `POST /integrations/delivery-events` | Integration authentication and property scope required, then **403** because physical fleet authority is not commissioned. Read-only telemetry does not authorise journey events. |

Approved items contain `catalogue_id`, `name`, `category`, positive numeric `quantity` and `unit`. Identity and units must agree with approved catalogue data before scheduling. Boolean quantities/weights are not measurements. Dimensions are three positive finite measured values in centimetres. Unavailable capacity, dimensions, sensor state and equipment measurements stay null/unknown.

Receipt items contain `name`, nonnegative finite numeric `quantity` and `unit`. Every approved item must be recorded in order. A changed quantity requires an explanation. Codes expire after ten minutes, are bound to a delivery, have five failed attempts, are invalidated on replacement and are consumed by a receipt. Existing owner authentication and stage/revision guards continue to apply; possession of a code never grants access to someone else's delivery.

The fleet event shape is `{event_id, delivery_id, mission_id, robot_id, timestamp, status, reason}`. Correlation, event-ID replay, conflicting duplicate payloads, order, capture freshness and allowed state transitions are validated by the internal receiver. Exception events require a reason. Supported event statuses are travelling to pickup, awaiting loading, in transit, arrived, awaiting receipt, failed, on hold and return required. This contract is provided for later integration; no dispatch authority or motion endpoint is exposed in this release.

Errors are operationally significant: `401/403` for missing or inappropriate authority, `404` for unavailable/scoped records, `409` for stale revisions or ineligible stages, `410` for expired/exhausted receipt codes, and `422` for invalid measurements, missing evidence or incorrect material receipts. Clients must refresh current records after conflicts instead of retrying a changed payload as an older operation.
