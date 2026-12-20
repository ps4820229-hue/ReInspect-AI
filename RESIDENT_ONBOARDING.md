# Resident onboarding

Managers use **Residents → Invite resident** to bind a single-use invitation to an intended contact, property, building, floor, unit, membership type and optional tenancy end. Default invitation lifetime is 24 hours; the manager can choose 1–168 hours. `Property.settings.invitation_expiry_hours` controls the default.

The QR, link and 12-character pairing code are shown once. Save them securely and deliver them through an established channel. Generation does not imply email/SMS delivery. Link secrets use a URL fragment, are removed from the resident address bar after reading, and are never stored in database plaintext. Regeneration invalidates the preceding token and contact challenges. Redeemed invitations cannot be regenerated, including after revocation.

Residents select **Join your apartment**, enter the invitation and its intended contact, review the apartment, and complete account setup. Existing approved residents sign in directly. New accounts receive `pending_contact` or `pending_approval`, with no operational property access. A manager must approve the exact membership after verification. Rejection includes a resident-visible reason. Deactivation deletes active sessions and blocks future property access; it retains maintenance and audit history. Expired tenancy is denied even for an existing session.

## Contact delivery

SMTP email verification requires `REINSPECT_SMTP_HOST`, `REINSPECT_SMTP_FROM`, optional `REINSPECT_SMTP_PORT` (465 by default), `REINSPECT_SMTP_USER` and `REINSPECT_SMTP_PASSWORD`. Port 465 uses TLS; other ports use STARTTLS with certificate verification. Codes expire after 10 minutes, are hashed and attempt-limited. No email is sent by an unconfigured installation. Configure an actual sender and test deliverability before enabling this path.

SMS is not implemented. Mobile invitations support independent manager contact verification, not fake SMS delivery. With no configured provider, account setup creates a pending contact-verification request. The manager must independently check the intended contact and apartment details, record the verification method and then separately approve access. Possession of the pairing code alone is explicitly insufficient.

Account recovery through email uses a separate purpose-bound challenge and generic account-discovery response. Password reset revokes all sessions. With no delivery provider the resident is directed to management; there is no universal recovery code or unauthenticated password reset.

## Security and deployment

Run the supported single-worker server so in-process IP/contact rate limits are shared by all requests. Multi-worker or multi-host deployments require a shared rate-limit service before deployment. Invitations use conditional database updates to prevent concurrent redemption/rotation. A resident cannot supply membership property or unit during redemption. A role other than resident cannot claim an invitation as a resident account.

Camera QR scanning uses the native detector when available and the bundled `jsqr` fallback. Camera permission and a secure browser context are required. The invitation link and pairing-code entry remain available without a camera. A real camera and external email/SMS delivery were not exercised in local automated tests.
