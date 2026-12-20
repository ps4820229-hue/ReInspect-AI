# Resident feature matrix

| Area | Working software | Boundary |
| --- | --- | --- |
| Access | Email/mobile sign-in, manager-bound code/link/QR invitation, pending state, independent contact attestation, approval/rejection/revocation, expiry, recovery API | SMTP must be configured for email codes; SMS is unavailable |
| Home | Personal greeting, property/unit, issue and cleaning actions, active requests, recent updates, real announcements, manager contact and messages | Empty states reflect missing configuration; no synthetic production metrics |
| Reporting | Shared/private scope, property-specific multiline selectors, precise location/instructions, camera/file inputs, up to five images, preview/removal, local text drafts, safe retries and full request-ID receipt | Real camera and physical-device capture need device acceptance testing |
| Requests | Search, category/status/date filters, timeline, edit/withdraw at submission stage, comments/photos, manager replies, before/after evidence, resolved confirmation/feedback/reopening, rejected reconsideration | Category/location changes require withdrawal and a new request |
| Notifications | Numerical badge, all/unread, read/unread, mark-all, menu/swipe deletion, multiselect, clear confirmation, undo, date grouping, request links and stable-event dedupe | In-app delivery; no push/SMS/email notifications are implied |
| Profile | Photo/name, contact verification state, manager-controlled membership, notifications preference, light/dark/system, English/Tamil, password change/recovery, privacy and logout | Preference does not suppress required in-app maintenance history |
| Offline/PWA | Public app shell cache, per-account draft recovery, failed-upload retry, acknowledged submission only, session expiry, install manifest/icons | Real radio-off, OS keyboard, install and camera tests remain device acceptance work |
| Manager integration | Invitations, contact verification, approvals/history, contact/announcements/messages, complaint conversation and private-unit human review | Other manager views retain their completed design |
| Privacy | Own requests and request-scoped evidence, membership expiry, no resident fleet access, notification soft-delete isolation | No physical hardware permission is granted |
