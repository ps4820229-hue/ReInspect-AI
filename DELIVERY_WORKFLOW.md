# Material request and receipt workflow

1. The assigned worker requests one or more supplies using the existing task support form, with names, categories, positive quantities, units, reason, urgency, optional photograph/notes and an authorised shared destination. Its idempotency key prevents duplicate support records on retry.
2. The manager reviews the linked material delivery. Approval or rejection requires a recorded reason. Approved quantities and catalogue references can be adjusted in the delivery plan, with a pickup point, destination, approved loader and optional equipment/schedule.
3. The manager records preparation and readiness. Every planning and configuration restriction remains visible. Missing catalogue approval, cargo verification, map/location commissioning, real equipment availability or measured payload data blocks scheduling.
4. Scheduling records an existing fleet `Mission` in `PENDING_APPROVAL` with type `material_delivery` and the two checkpoint references. It does not dispatch, generate a route, move equipment or infer progress.
5. A separately commissioned external fleet system would own physical journey events. This distribution rejects those HTTP events. Isolated tests call the internal mock receiver to verify state correlation and ordering; they do not operate hardware.
6. The assigned authorised loader must attest that actual cargo is loaded and secured. Arrival alone does not establish receipt. The intended worker then confirms each received quantity using their authenticated account or a delivery-bound, short-lived single-use code.
7. Matching receipt quantities produce `DELIVERED`; missing/incorrect quantities or a reported discrepancy produce `RETURN_REQUIRED`. A manager may resolve and cancel the exception with a reason. An independent manual handoff is supported before any robot mission is attached, with actual quantities, intended recipient and manager attestation. It records human delivery provenance and does not claim a robot journey.

| State | Meaning / authority |
|---|---|
| `REQUESTED` | Worker support request linked |
| `APPROVED` | Manager approval recorded |
| `PREPARING` | Manager preparation record |
| `READY_FOR_PICKUP` | Manager readiness record |
| `AWAITING_DISPATCH` | Eligible mission plan recorded; dispatch remains disabled |
| `TRAVELLING_TO_PICKUP` | External fleet journey event; receiver uncommissioned here |
| `AWAITING_LOADING` | External fleet pickup arrival event |
| `LOADED` | Assigned approved loader manually confirms securing |
| `IN_TRANSIT` | External fleet event after loading |
| `ARRIVED` | External fleet destination-arrival event |
| `AWAITING_RECEIPT` | External fleet event allowing intended recipient confirmation |
| `DELIVERED` | Actual matching recipient receipt or audited manual handoff |
| `REJECTED` | Manager rejects an unapproved request |
| `CANCELLED` | Eligible request/plan cancelled, or exception resolved and cancelled |
| `ON_HOLD` | Recorded preparation or fleet safety hold; original stage/authority retained |
| `FAILED` | Recorded fleet failure with operational reason |
| `RETURN_REQUIRED` | Receipt discrepancy or authorised fleet return requirement |

Application preparation holds resume to their recorded prior stage. Once a mission exists the plan cannot be rebound. A fleet-origin hold cannot be resumed, cancelled or overwritten through manager preparation controls. Physical safety resolution requires a separately commissioned fleet authority. Existing records and earlier events remain available in history.
