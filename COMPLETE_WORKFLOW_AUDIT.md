# Complete operational workflow audit

Date: 20 December 2026. Scope: the existing administrator, manager, resident and worker applications, their shared backend and durable workflow records. The existing visual design, deployment configuration and hardware protections are retained.

This audit uses disposable test databases, generated test photographs and explicitly isolated observation fixtures. These tests establish application behaviour; they do not represent genuine defects, repairs, camera measurements, mapped locations or completed robot journeys. The owner has confirmed that Jetson integration and on-demand LiDAR implementation are complete. This audit does not reconfigure that connection.

## Findings and completed changes

| Area | Finding | Result |
| --- | --- | --- |
| Passive Jetson observation | Ingestion and private evidence review existed, but did not complete the manager notification-to-maintenance handoff | Added idempotent manager notification, direct observation links and an explicit manager-confirmed maintenance bridge |
| Repeated observations | Repeated frames must not create parallel open maintenance tickets | Reuses an existing open ticket for the same property, location and category; records each source observation separately |
| Camera access | Server grants and expiry existed; renewal needed clearer deliberate controls | Added account selection, duration, countdown, explicit renewal acknowledgement, revoke and separate evidence permission controls |
| Administrator and manager inboxes | Bulk operations needed property scoping; lists needed consistent search, sort and bounded display | Added a versioned property-scoped bulk-action route, unread counts, search, read filters, date sort, pagination and timed undo |
| Resident and worker inboxes | Long lists needed matching search and ordering | Added search, sorting and bounded load-more controls using the existing mobile layout; Tamil labels supplied |
| Existing resident, worker and delivery flows | Substantial functionality already existed | Reused and exercised those workflows rather than introducing parallel implementations |

## AI observation to maintenance

1. A bound integration identity submits an authorised observation and private evidence through the existing version 2 ingestion contracts.
2. The first accepted observation creates manager notifications. An idempotent replay does not create another notification or ticket.
3. The notification opens the selected observation, including observations outside the currently loaded page.
4. The manager can review, dismiss or return an observation for review. A model confidence score does not confirm a defect.
5. To create maintenance, the manager must review the evidence, choose a supported category and an existing active shared checkpoint on the robot's registered floor, explain the findings, and explicitly attest both evidence review and location confirmation.
6. Evidence must have arrived. A dismissed observation must be reopened for review before confirmation. Private, inactive, cross-property or invented locations are rejected.
7. The system creates or reuses an open maintenance ticket and records the human decision and source observation. Original confidence, location and localization claims remain unchanged. No map alignment is inferred.
8. Existing assignment, priority and deadline controls assign an approved worker and send the worker a notification.
9. The worker accepts and starts work, can report blockage and request materials, records progress and repair photographs, then submits completion for verification.
10. The manager independently verifies completion using the existing verification requirements. A continuing issue reopens the work. A verified repair can then be closed, with maintenance history and notifications retained.

The complete repair/reopen/repair/verify/close chain is covered by `tests/test_operational_workflow_audit.py`. Worker completion alone does not close the ticket. Private Jetson inspection evidence remains manager-only; workers receive maintenance instructions and their authorised task evidence, not copied private AI images or manager internal notes.

### Backward-compatible manager API addition

The existing ingestion, review and authentication contracts are unchanged. New manager-only operations use the existing `/api/v2/manager` namespace and identify the additive maintenance response as `schema_version: "2.1"`.

| Method and path | Purpose |
| --- | --- |
| `GET /api/v2/manager/passive-observations/{id}` | Retrieve an authorised individual observation for notification links |
| `GET /api/v2/manager/passive-observations/{id}/maintenance` | Read its explicit maintenance association, if any |
| `POST /api/v2/manager/passive-observations/{id}/maintenance` | Record a deliberate human confirmation and create or reuse maintenance |
| `GET /api/v2/manager/work-orders/{id}/inspection-origins` | Read manager-only observation provenance |

Confirmation request:

```json
{
  "schema_version": "2.1",
  "checkpoint_id": "an-existing-authorised-shared-checkpoint",
  "category": "suspected_wall_crack",
  "reason": "The manager's independently reviewed maintenance findings",
  "evidence_reviewed": true,
  "location_confirmed": true
}
```

The example is a request shape, not an operational observation or location. Both confirmation flags must be JSON booleans and true. Unknown fields and unsupported categories are rejected. Missing evidence or a conflicting existing decision returns `409`; inaccessible records return `404`; invalid selections return `422`. A repeated matching confirmation returns its existing link with `created_ticket: false`. Responses explicitly retain `automatic_confirmation: false`, `map_alignment_verified: false` and `evidence_shared_with_worker: false`.

Associations use the existing property-scoped management-record storage. No database schema change, record reset or migration is required for this addition.

## Resident complaint lifecycle

Existing invitation, contact verification and manager approval govern new resident membership. The resident is associated with an authorised unit; private-unit requests cannot be redirected to another resident's unit. Shared locations must be configured legitimate locations.

Residents can submit a complaint and photographs, read their own request timeline and messages, receive updates, review resolution, reopen an unresolved complaint and submit feedback. Management review and maintenance assignment use the existing workflow. Backend owner/property checks apply to detail and evidence routes as well as lists; guessing another request identifier does not grant access. Residents have no robot control or live camera permission.

The existing request filters and bounded list now include explicit newest/oldest ordering, with Tamil labels and pagination reset when the order changes.

Evidence: `tests/test_final_ecosystem.py`, `tests/test_resident_workflows.py`, `tests/test_ecosystem_completion.py` and the cross-dashboard results report.

## Worker lifecycle

The worker workspace exposes assigned tasks, priority, deadlines, task history and manager feedback. Revision checks and idempotency keys protect state-changing actions. Actions include acceptance, start, progress, blockage/pause, resume and completion. Task support and supplies requests retain their manager decision and delivery links. Completion evidence is reviewed through the existing independent verification flow.

The browser audit includes 390-pixel mobile layouts, tablets, desktop widths, light/dark themes and English/Tamil worker views. This is responsive browser coverage, not a claim of testing every physical handset or camera.

## Materials and recurring delivery

Existing delivery planning supports configured pickup/destination checkpoints, material descriptions, quantities, verified weight/capacity constraints, an assigned robot and authorised loading/receiving personnel. One-time and recurring schedules, including daily and weekly schedules, reuse the existing scheduling implementation.

Each trip retains its own loading confirmation, receipt, discrepancy and cancellation history. Recurrence does not manufacture confirmation for subsequent trips. Failure/hold controls preserve completed receipts and prevent a generic support action from bypassing an active cargo journey. Read-only sensor publishers cannot authorise delivery events.

Physical dispatch remains disabled. A scheduled or approved plan is not a physically completed delivery. Tests with delivery event fixtures establish state-machine behaviour only; hardware commissioning and genuine loading/receipt evidence remain required for actual operation.

## Camera access and privacy

Only administrators manage camera policy and grants. A grant names an active administrator or manager in the robot's property, has an explicit duration and expires server-side. Evidence capture is separately selected. Renewing access requires a fresh acknowledgement; opening a page or advancing the countdown does not renew a grant or start video.

Grant revocation stops affected sessions and invalidates pending evidence requests where permission no longer applies. Existing backend checks cover expiry, logout, inactivity, publisher disconnect, privacy revision changes, strict video-only signaling and stale frames. Residents, workers and publisher identities cannot use viewer endpoints.

This audit does not renew operational permissions or assert that software checks independently prove physical redaction. Publisher privacy enforcement and current policy revisions remain required for real streams.

## Cross-dashboard consistency and release evidence

Notifications, tickets, assignment progress, verification and history use shared durable backend records. Inbox mutation is scoped to its owner and authorised property. Property-scoped bulk actions avoid changing another property's inbox unintentionally. Deleted notifications have a bounded undo period; deleting a notification does not delete a maintenance record.

Administrator and manager bulk operations use `POST /api/v2/notifications/actions?property_id={id}` with the existing action request body. The original version 1 endpoint and `InboxAction` schema remain byte-compatible. The versioned route requires an administrator or manager and checks property membership before sharing the existing owner-safe action implementation. Residents and workers continue using their unchanged role-specific routes.

See [cross-dashboard test results](CROSS_DASHBOARD_TEST_RESULTS.md), [role permissions](ROLE_PERMISSION_MATRIX.md), [remaining gaps](REMAINING_FUNCTIONAL_GAPS.md) and [release checklist](FINAL_RELEASE_CHECKLIST.md). Historical audit reports remain traceable but do not supersede this operational audit's scope and dated evidence.
