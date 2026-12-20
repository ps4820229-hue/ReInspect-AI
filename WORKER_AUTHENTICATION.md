# Worker authentication and approval

A manager opens Technicians → Add worker, supplies the property, employee ID, contact and employment details, and chooses an existing technician when appropriate. The single-use link carries its secret in the URL fragment; the QR encodes that same link. The alternative pairing code is independently random. Only hashes are stored. Links expire, can be revoked or regenerated before use, and are bound to the invited contact and technician.

A worker validates the invitation and establishes their own password. Existing identities must prove their existing password; resident or manager accounts cannot be converted. Redemption is atomic and cannot create two worker identities. A worker role and the invited property are server assigned, never client selected.

With a configured SMTP provider, time-limited purpose-bound contact codes can verify email. Without a delivery provider, the application explicitly requires manager contact attestation followed by a separate approval. It never pretends to send an OTP. Pending users can see onboarding, their own profile and password functions but cannot access work.

Membership and employment expiry are enforced on every request. Suspension revokes existing sessions. Reactivation is an explicit manager decision with a reason; updating an expired contract cannot silently restore access. Recovery requires a delivered purpose-bound code and revokes sessions after password change. Passwords use the existing established password hashing implementation; no plaintext passwords or invitation secrets are included in the release.

Production has no seeded worker password. Workers join through manager invitations. Isolated QA credentials are excluded from archives and are unrelated to production accounts.
