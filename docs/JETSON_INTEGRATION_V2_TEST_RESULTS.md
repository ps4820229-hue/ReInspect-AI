> Public export: addresses in this historical document are documentation examples, not connection configuration. Consult docs/release/RELEASE_VALIDATION.md for this release.

# Jetson integration v2 validation

20 December 2026. Tests use isolated software inputs and do not establish physical camera, LiDAR, model or navigation performance. No hardware command was issued. Existing industrial reference materials were not modified.

## Contract and regression checks

The final complete backend run passed **576 tests** in **360.88 seconds**. The separately exercised encrypted-credential receiver passed **20 additional tests** in 0.95 seconds using real age with disposable keys; that optional utility suite was added after the main run began. An earlier complete run also passed 543 tests before the final activation/staging additions. The existing authentication definitions and permission helpers remain unchanged. Every previous exported operation and component is compared against the immutable pre-integration snapshot, with only the optional nullable FPS component addition allowed. The preexisting administrator diagnostics projection is separately pinned to its original source and operation.

- **59 JavaScript tests passed**, including exact decoded camera-frame association, late/out-of-order metadata, freeze/stale rejection and existing map/draft/input helpers.
- **14 optional camera publisher tests passed**, including real software WebRTC decoding with two viewers sharing one source and independent teardown. This uses generated software frames, not a physical camera.
- TypeScript checking, all four production builds and PWA asset generation passed.
- Real Alembic upgrade → populate new tables → downgrade to 0012 → re-upgrade passed in an isolated copied database. All original rows, columns, indexes and constraints were compared; foreign keys remained valid.
- Access checks cover administrator/manager scopes, resident/worker/integration read denial, wrong properties, inactive memberships/principals, binding expiry/revision/revocation, capture timing and privacy restrictions.
- Staging checks cover unknown spatial fields, no operational authority, immutable global identity, concurrent device registration, scope/role denial and promotion out of the pending list without deleting history.

## Browser inspection across all four applications

**318 responsive route/theme/language cases passed**, with no route alerts, page overflow or visible text controls below 16 px. These cover all 40 established routes:

| Application | Routes | Cases | Coverage |
|---|---:|---:|---|
| Administrator | 12 | 72 | 390/768/1440 px, light/dark |
| Manager | 15 | 90 | 390/768/1440 px, light/dark |
| Resident | 6 | 72 | 390/768/1440 px, English/Tamil, light/dark |
| Worker | 7 | 84 | 390/768/1440 px, English/Tamil, light/dark |

The new administrator publishing-permission form, unverified/stale raw sensor state, unknown-floor asset card and manager private observation/authorization/review panel also received focused visual inspection. No permission-grant action was performed through the browser. Evidence imagery in the isolated workspace is visibly labeled synthetic protocol input and is never represented as a physical camera capture.

Machine-readable cases: `verification/jetson-v2/responsive-cases.json`. Selected screenshots: `screenshots/jetson-v2/`.

## Actual local deployment

The genuine local database was backed up privately before migration. Upgrade from `c126d1900012` to **`c126d2000015`** preserved **all rows in all 49 existing tables** byte-for-byte under a deterministic row snapshot. Database integrity and foreign-key checks passed. Seven new integration tables were added. Existing usernames, passwords, memberships and role permissions were retained.

All four workspaces are healthy at `http://127.0.0.1:8790/{admin,manager,resident,worker}/`. The known Jetson identity is staged with no fabricated floor/map/pose or operational authority. Only the explicit dedicated integration principal and owner-requested staging/audit records were added; no actual scan, camera frame or AI observation was invented in this primary workspace.

## TLS and restricted SSH

- **34 transport tests passed**: 22 proxy and 12 lifecycle/ownership checks. These cover fixed loopback routing, host rejection, hop headers, body limits, HTTP truncation, both WebSocket close directions, exact owned-PID checks, partial certificate preservation and safety flags.
- **4 SSH activation tests passed**, using actual OpenSSH syntax/effective-policy parsing with disposable host keys, pinned public-key identity and unrelated-user policy checks.
- Managed TLS is listening on **127.0.0.1:9443**. CA/hostname-verified health, all four HTTPS entry pages, dedicated integration login/current identity/logout and post-logout denial passed. WSS same-origin handshake passed and the integration identity correctly received 4401 for human dashboard events.
- The owner-authorized dedicated SSH account was activated using the real supplied public key, with no private key import. Actual installation validated the candidate and installed SSH configuration before service reload. Its current effective policy matches source `192.0.2.55`, sole destination `127.0.0.1:9443`, local TCP forwarding, no shell/session/SFTP/password/agent/X11/remote/UNIX/TUN access. Public host-key identity is unchanged.
- Two ICMP replies were received from `192.0.2.55`. This proves limited network reachability only. Actual private-key authentication through that account must be tested by Codex 1, where the private key resides.
- The dedicated application credential envelope is separately encrypted for that Jetson public key using the established age CLI. No plaintext password, bearer token, SSH/server/CA private key or runtime database belongs in a handoff ZIP. Actual recipient decryption/installation remains unverified on this laptop.

## Fresh source installation

The curated source ZIP passed integrity, required-file, manifest and portability validation. A fresh extraction installed its own pinned Python and npm dependencies, typechecked and built all four applications, verified the contract hashes, created a new empty database at migration 0015, and served all four applications with HTTP 200 on isolated port 8814. No operational inventory was seeded. The test service was stopped afterward. Actual dedicated-credential and TLS/CA private-key bytes were checked against selected source and handoff files and were absent.

## Remaining acceptance boundaries

Actual Jetson key authentication and forwarded HTTPS, recipient credential installation, physical clock accuracy/outgoing RTP instrumentation, private WebRTC ICE media, fresh camera playback/evidence/overlay alignment, real scans/models and resource-priority measurements remain hardware-side acceptance work. Real spatial registration and explicit scoped publishing/inspection/privacy/viewing approvals are still required. Unknown values remain unknown. No camera streaming or physical movement is automatically enabled by this deployment.
