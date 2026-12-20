# Resident security review

Implemented and covered by isolated HTTP tests:

- Property scope requires an active membership whose tenancy has not expired. Pending/rejected/revoked/inactive memberships cannot access config, requests, evidence or notifications.
- Residents cannot access manager endpoints, fleet telemetry or mission controls, approve themselves, change membership details or read another resident's report.
- Invitation and contact challenges use secure random secrets and stored hashes. Single-use redemption, expiry, challenge-purpose binding, contact binding, compare-and-update rotation and redemption guards are enforced on the server.
- Existing approved residents remain approved during migration. No universal pairing or recovery secret exists.
- Deactivation/password reset revoke sessions. Websocket authentication is revalidated and rejects inactive/expired resident access.
- Backend photograph processing accepts JPEG/PNG/WebP, verifies content, limits uploads to 15 MB and 30 million pixels, and re-encodes to JPEG. Reports only accept the authenticated user's images for the chosen property.
- Request-scoped evidence grants access only to photographs attached to that resident's request, its messages and associated repair/verification evidence. It does not grant general access to another owner's evidence endpoint.
- Shared work orders never expose another resident's original photograph. Resident timelines omit raw internal manager notes, technician contact details and robot/mission identifiers.
- Private-unit requests use inactive checkpoints with null map coordinates and a server-bound unit. Mission creation, admission, simulator scheduling and inspection ingestion reject these locations. A private unit cannot be enabled as a navigation checkpoint.
- Private-unit resolution requires a completed technician assignment, manager attestation, review notes and an independent manager-owned photograph uploaded after recorded repair completion. This is explicitly human review, not AI certification. Upload timestamps cannot prove when an image was originally captured; the manager remains responsible for independent inspection.
- Request IDs bind idempotency keys to user and complete canonical payload. Changed content cannot reuse an acknowledged submission key. Optimistic revisions reject stale edits and work-order decisions.
- Notification dismissal is owner-scoped soft deletion and never changes maintenance/audit history.
- API responses and evidence are not cached by the service worker. Public installation assets alone are cached. Drafts are namespaced by resident ID, removed on sign-out and purged when a different account is active. No persistent property snapshot is retained. Shared-device operating-system/browser security remains necessary for on-device drafts.

## Deployment boundaries

This local distribution binds to loopback and runs one worker. Use HTTPS and secure session cookies if adapting it for an external deployment; configure a reverse proxy, a shared limiter for multiple processes, backups, retention and operational monitoring. Cookie Secure is intentionally false for the documented localhost HTTP workflow. Passwords reuse the existing PBKDF2 implementation. Sessions are opaque and expire after 12 hours.

SMTP is optional and disabled until explicitly configured. SMS, push delivery and actual camera hardware were not independently commissioned. No robot, ROS, serial, motor, Jetson or Arduino service was contacted. The administrator portal and original industrial source archives were not modified.
