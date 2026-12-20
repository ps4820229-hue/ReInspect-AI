# Cross-dashboard integration audit

All four applications use the single database selected by `DATABASE_URL`. They do not copy operational entities into app-specific databases. The development workspace remains a separate explicitly selected environment. No production records are seeded to satisfy a setup prerequisite.

## Record ownership and relationships

| Record | Canonical source | Integration and access |
|---|---|---|
| Property/building/floor/apartment | `properties`, `buildings`, `floors`, `units` | Administrator configuration and manager settings use the same IDs. Membership scope is checked server-side; hierarchy/property consistency is checked for unit assignment. |
| Resident/worker/account | `users`, `memberships`, `technicians` | Separate role sessions; worker binds to existing technician; contact proof and approval are independent. An active resident without a unit retains shared-area access. |
| Robot and cargo/capability | `robots`, `capabilities`, `management_records` | Registration reuses one service from admin and manager. Inventory never supplies invented pose/connection/commissioning. |
| Map/revision | `admin_map_versions`, active `floors` references, `management_records(kind=map)` | Publication updates the manager's existing map record transactionally. No duplicate import. Map bundles are stored separately under a server-managed root. |
| Station/checkpoint/restricted zone | Revision annotations, canonical `checkpoints`/`zones`, revision-linked map records | New revision creates new canonical IDs. Historical checkpoint/mission references retain their original coordinates and revision; obsolete overlays are hidden. |
| Mission/workflow/schedule | `missions`, `mission_events`, `admin_workflows`, `workflow_schedules`, `workflow_occurrences` | A due schedule requests review; no approval or physical motion occurs. Bounded stable occurrence IDs prevent duplicate requests and restart bursts. |
| Complaint/work order/maintenance evidence | `complaints`, `tickets`, `assignments`, `worker_updates`, `ticket_history`, `evidence`, `verifications` | Complaint submission links an existing/open ticket where appropriate; worker assignment/evidence flows into manager review and resident progress. Worker cannot self-verify/close. |
| Material request/delivery | `support_requests`, `deliveries`, `delivery_events` | Task requests, independent replenishment and transportation share records and transitions. Nullable task FKs are genuine absence, never a fabricated complaint. |
| Notification | `notifications` | Per-user/per-property audience, stable event keys, soft deletion and batch undo. Deletion does not delete operational entities or evidence. |

## Corrections made

- Added a shared operational inbox and unread counter for administrator and manager; retained the resident and worker inboxes. Complaints, ticket transitions, worker support/progress and map publications now reach the explicitly scoped staff audience.
- Added apartment completion requests and an Apartment assignments queue. A manager records a verified unit and reason with compare-and-swap protection. Existing accounts and historical complaint locations remain unchanged. Invalid/cross-property unit relationships cannot authorize a private report.
- Added Material transportation in New mission using the existing delivery and shared schedule engine. Station sequences and workflow recurrence remain separate. Every trip/leg has distinct loading and receipt records.
- Added guided delivery setup links instead of inserting catalogue/station/cargo fixtures into the live property.
- Preserved industrial reference projects and all existing four-role functionality. Only the new ReInspect repository is changed.

## Notification semantics

Resident complaint submission and manager review; worker assignment/acceptance/start; material request/approval/preparation/receipt; repair evidence submission; independent reinspection/human review; verified closure and reopening have persistent notification paths. Manager/admin recipients are active members of the affected property; resident recipients are linked to the affected complaint; worker recipients are the actual assignee/requester/authorised recipient. New generic actions enforce owner+property scope for all four roles.

Read/unread and individual/bulk soft deletion are tested. Undo restores only the caller's deletion batch within 30 seconds. The browser exercised apartment-request arrival in the manager inbox. API tests independently verify delete/undo for every role and preserve complaint rows. A status update does not imply an external email/SMS was sent.

See `END_TO_END_TEST_RESULTS.md` for the executed workflows and `FINAL_REMAINING_ISSUES.md` for hardware/provider boundaries.
