# Worker feature matrix

| Area | Implemented behavior | Boundary |
|---|---|---|
| Access | Manager-bound QR/link/code, email/mobile sign-in, expiry, pending contact and approval, recovery | SMTP must be configured for actual email; no SMS provider |
| Directory | Existing technician reuse, employee ID, department, specialisation, employment, availability, suspend/reactivate, history | Worker cannot change role, employment or property |
| Work | Own offers, accept/decline with reason, start, progress, pause/reason/resume, repair submission | No self-verification or final closure |
| Evidence | Original issue, own uploads, repair photos, functional review, documented photo restriction | No access to unrelated evidence or residents' contact details |
| Support | Multiple material quantities, optional photo/destination, assistance, clarification and reassignment | Material transport is the next integrated stage |
| History | Completed, declined, reassigned, reopened and submitted work with actual timestamps | No invented performance statistics |
| Inbox | Read/unread, filters, select/delete, clear confirmation, timed undo, task links | Owner and property scoped |
| Profile | Name/photo, verified contact, own employee details, theme, language, password, sign-out | Manager owns organisational fields |
| Reliability | Revisions, idempotent retries, account-scoped drafts, compression, upload retry, PWA shell | Actual device installation, hardware camera and radio-off acceptance remain deployment checks |
| Languages | English/Tamil navigation, workflows, validation templates, statuses, alerts, local fonts | User-authored names, notes and addresses retain their original language |
| Integration | Resident progress, manager work orders, independent review, source contracts | No physical AMR connection or second vision model |
