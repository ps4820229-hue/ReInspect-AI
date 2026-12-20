# Security and access boundaries

ReInspect AI is submitted as a local property-management application with prepared integration interfaces. The supplied application does not operate a physical robot. Hardware commissioning, external HTTPS deployment, network policy and Jetson service supervision remain separate operator tasks. See [DEPLOYMENT.md](DEPLOYMENT.md) and [JETSON_CONNECTION_CHECKLIST.md](JETSON_CONNECTION_CHECKLIST.md).

## Authentication and property isolation

The existing authentication interface is frozen for this submission. Role-scoped bearer sessions are checked by the backend against active identities, expiry and property membership. The four browser applications retain separate session storage; a visible menu or client-side role check is never sufficient authorization. Residents and workers additionally follow their existing contact-verification and approval policies. The separately provisioned integration role is for property-scoped machine ingestion, not an administrator account.

Use unique private credentials for a real deployment. Source and fresh installers ship no shared password or default bearer token. Local evaluation credentials, if already provisioned by the owner, belong only to that owner's private runtime and must not be reused for a network-accessible deployment. Do not place credentials in issue reports, screenshots, Git history, API URLs, process arguments or shared archives. The initializer, administrator CLI and integration CLI accept passwords through an interactive hidden prompt; their existing authorization rules remain in effect.

The existing backend has login-attempt throttling, same-origin checks for state-changing browser requests, security response headers and explicit property checks. These protections remain enabled. Use one same-origin HTTPS reverse proxy for remote deployment; do not add wildcard CORS or trust arbitrary forwarded headers. The prepared proxy accepts forwarding information only from the local operator-managed upstream boundary. No public listener or tunnel is activated by the package.

## Camera, evidence and physical safety

Live video is off by default and starts only from an explicit authorized administrator/manager request with an active robot policy and individual viewing grant. Residents and workers are denied by the backend. Bounded viewing sessions, publisher demand leases, logout/expiry/revocation checks and server cleanup terminate media demand. The publisher must fail closed on expired authority, enforce property/privacy-zone policy and remove stale images from live presentation. These requirements are part of the existing frozen camera contract.

No microphone is enabled. No continuous video recording/upload is introduced. Evidence requires an explicit authorized capture request and the exact privacy-processed frame. Keep evidence and map storage outside public asset roots, with restrictive local permissions and operator-defined retention/backups. Audit records identify actions without retaining bearer credentials or signaling SDP as ordinary logs. A private VPN route does not replace camera grants or privacy masking.

Local AI inference and camera acquisition are owned by Codex 1's Jetson service. Video start/stop must never reopen the camera per viewer or stop inference. The expected camera is the FINGERS USB webcam on NVIDIA Jetson Orin Nano 8GB; Intel RealSense is not required. Physical dispatch, live control transport, Arduino writes and navigation commands remain disabled in this application build.

## Deployment and secrets

- `.env`, runtime databases, evidence, private tokens, keys, logs, virtual environments and dependency caches are excluded from Git and submission packaging. `.env.example` contains configuration names and non-secret defaults only.
- Use the supplied pinned Python and npm lockfiles; install through `scripts/setup.sh` in a virtual environment. Startup performs checks instead of silently installing/upgrading dependencies.
- Bind the backend to loopback. The inactive private HTTPS template requires an exact private interface, authorized source network and a hostname-matching trusted certificate. Certificate and hostname verification must stay enabled.
- Provision a dedicated integration identity with `scripts/provision-integration.py`. Restrict it to its property. Use explicit credential rotation to revoke its existing sessions; revoke an identity if the Jetson or its secret store is compromised.
- The connection validator refuses redirects and non-loopback plaintext origins. A supplied token file must be operator-owned, non-symlinked and mode 600 on POSIX. Keep secrets in a protected service configuration outside the repository.
- Treat backups as sensitive production data. Restore a matched database/runtime/map/source set and verify access before reconnecting integrations. Never put a genuine database into the competition ZIP.

## Reporting and current limits

Report a suspected vulnerability privately to the project owner through an already established private channel. Include the affected revision, role, reproducible steps and sanitized logs; exclude real resident data, credentials and live video. No public security mailbox or response-time commitment is invented for this submission.

The backend uses a single-process local deployment. Its in-process login-attempt history is not a distributed rate limiter. This package does not claim independent penetration testing, production certification, network segmentation, hardware safety certification or verified physical commissioning. Private HTTPS activation, real Jetson/WebRTC routing, actual sensor behavior and retention policy must be reviewed and accepted before operational deployment. Actual software test results appear in the final audit reports; a passing software test is not proof of physical readiness.
