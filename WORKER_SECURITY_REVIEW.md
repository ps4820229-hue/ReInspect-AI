# Worker security review

The worker role is separately enforced server side. Every task/evidence/action lookup verifies technician identity, approved and unexpired membership, property and assignment ownership. Manager-only directory, fleet, verification, closure and other residents' requests reject workers. Worker profile input cannot change employee ID, role, contact approval, organisational details or property.

Invitations and codes store hashes only, have explicit purpose and expiry, and cannot be reused across resident and worker flows. Atomic single-use redemption prevents concurrent accounts. Contact verification and approval are separate decisions. Password recovery does not enumerate accounts and revokes existing sessions. SMTP delivery uses certificate-verified TLS; SMS remains unavailable.

Evidence is re-encoded, size/type validated and accessed through authenticated owner/assignment routes. Original photographs remain preserved. Review proof must be fresh manager-owned evidence, distinct from worker evidence; a documented manager-approved photography restriction is the explicit alternative. Workers cannot record their own verification or final closure.

Optimistic revisions guard assignment/task races; complete payload fingerprints protect idempotent action and support retries. Notifications are scoped and deletions are soft with a timed undo token. Text drafts are account scoped and purged on explicit sign-out/account change. Public PWA caching excludes API responses and private images.

Automated checks cover cross-property/role access, pending/suspended/expired users, malicious role fields, unrelated evidence, spent/expired/revoked invitations, concurrent redemption, purpose confusion, session revocation, stale actions, duplicate submissions and independent inspection requirements. This is application validation, not an external penetration-test certification. Hardware, provider delivery and operating-system acceptance are separate commissioning work.
