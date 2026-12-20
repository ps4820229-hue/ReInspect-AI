# Worker API

The exported `shared/contracts/openapi.json` is the authoritative request/response contract. Base path `/api/v1`; normal authenticated APIs require the existing session token, with same-origin CSRF protection for cookie-authenticated writes.

| Endpoint group | Purpose |
|---|---|
| `/worker/auth/options`, `/worker/auth/invitations/{validate,challenge,redeem}` | Public provider status and contact-bound onboarding |
| `/worker/auth/recovery`, `/worker/auth/recovery/complete` | Purpose-bound recovery; no account enumeration |
| `/worker/onboarding` | Own membership and contact approval state |
| `/worker/workspace`, `/worker/tasks`, `/worker/history` | Own directory context and assigned work |
| `/worker/tasks/{assignment_id}` | Attributed task, evidence, allowed actions and revisions |
| `/worker/tasks/{assignment_id}/actions` | accept, decline, start, progress, pause, resume, complete |
| `/worker/tasks/{assignment_id}/support` | Materials/assistance/clarification/reassignment request |
| `/worker/tasks/{assignment_id}/evidence/{evidence_id}` | Assignment-authorized image/optional thumbnail |
| `/worker/tasks/{assignment_id}/map` | Existing map with assigned shared checkpoint; no fleet data |
| `/worker/profile`, `/worker/password`, `/worker/availability` | Own permitted profile and availability |
| `/worker/notifications`, `/worker/notifications/actions` | Owned inbox; read/unread/delete/clear/undo |
| `/manager/workers`, `/manager/workers/{id}/profile`, `/manager/workers/{id}/decision` | Directory, employment, verification, approval and access control |
| `/manager/worker-invitations/{id}/{regenerate,revoke}` | One-time invitation lifecycle |
| `/manager/worker-support`, `/manager/worker-support/{id}/decision` | Scoped support review |
| `/manager/worker-progress`, `/manager/worker-inbox` | Attributed repair history and manager events |
| `/manager/worker-assignments/{id}/evidence-exception` | Documented photography restriction |
| `/manager/work-orders/{id}/human-verification` | Independent functional inspection; final closure stays separate |

Action submissions include `revision`, `ticket_revision`, `idempotency_key`, action-specific notes and evidence. Reusing the same key and payload returns the saved result; altered content or stale revisions returns409. Completion requires a substantive work description and owned uploaded evidence, unless the manager has documented a photography restriction. Material quantities must be finite positive numbers; booleans are rejected. Unknown fields, including role/property tampering on account flows, are rejected.

The WebSocket uses an authenticated first message, never a token in the URL. Workers receive only their task/inbox invalidations, with authoritative REST refetch on reconnect. Only managers receive robot telemetry.
