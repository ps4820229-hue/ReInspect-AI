> Public export: addresses in this historical document are documentation examples, not connection configuration. Consult docs/release/RELEASE_VALIDATION.md for this release.

# Existing deployment and integration handoff verification

Verified: 2026-12-20T06:42:32.040946+00:00.

The latest validated backend and all four compiled frontends are deployed at http://127.0.0.1:8790/. Deployment completed at 2026-12-20T06:38:44.762854+00:00 (12:08:44 IST). Before deployment, 162 backend/build files matched the validated release archive. One application restart was required; promotion/readiness took 7.51 seconds. No database migration was required. Previously loaded frontend chunks were retained for open clients.

Accounts, memberships, property/building/floor records, robot registration, integration device bindings, settings, map records and camera permissions matched the private before-update hashes, including after browser verification. The SQLite integrity and foreign-key checks passed. Existing integration credentials and the application environment were retained. Existing HTTPS on port 9443 passed validation against the existing CA. SSH/TLS and Jetson hardware services were not modified. Physical dispatch and the physical command transport remain disabled. Genuine publisher health telemetry remains visible in the robot dashboard; the raw LiDAR view remained off and no camera session was started.

## Rollback

Private backup: `[operator-local-path]`.

The backup contains a consistent pre-update database, private runtime/configuration copies, exact previous served frontend builds, the previous deployed LiDAR source snapshot and the current tested backend. All 619 manifest entries were rehashed successfully. `rollback.py` is available there for application rollback while retaining the current operational database. Database restoration is intentionally separate to avoid losing subsequent observations. The rollback script was syntax checked; an actual rollback was not invoked because deployment checks passed. Keep this private backup out of release packages.

## Actual browser verification

All 25 checks passed against the real port 8790 application, using separate browser contexts and the existing four role accounts. This did not attach to or modify the operator's existing browser session. Zero JavaScript exceptions and HTTP failures were recorded. The served mapping preparation workspace, mapping lifecycle safeguards, editor/localization tabs, manual controls, navigation/patrol components, material-delivery page and four role dashboards were inspected. Screenshots in `screenshots/deployment-mapping/` were visually reviewed for the map library, mapping workspace, robot control and manager missions. No operational map, mapping session, annotation, plan, patrol, mission or viewing session was created. The deployed administrator bundle also contains the latest annotation editor controls.

These are deployment/read-only checks, separate from the earlier 654 passing backend regression checks and isolated editor/navigation fixture checks. Rendering a component or delivering its source is not proof of hardware execution.

## Recovered map library

**0 registered map versions are available, compared with the reported 19.** Both the live property-scoped API and map dropdown/history agree with the read-only database count. The production map-image cache and managed map-storage directories are absent. The genuine Ground floor still retains its pre-existing map ID/revision reference, which is not an occupancy-map version or verified alignment. Other isolated QA databases contain synthetic test maps and were not used for recovery.

Actual thumbnails, map-specific metadata, map selection, zoom and waypoint editing of those 19 maps therefore cannot be verified. The earlier isolated fixture tests verify editor behavior only. No map or building/floor association was fabricated, and no unverified raw file was imported into the genuine Robotics Lab floor. Recover the exact genuine artifacts and their legitimate associations before publishing a map or preparing map-dependent navigation/patrols.

## Direct application links

Some controls share an existing page and require selecting the indicated tab or section. No new routes were added.

| Area | URL | Existing tab or section |
|---|---|---|
| Map management | [http://127.0.0.1:8790/admin/maps](http://127.0.0.1:8790/admin/maps) | Map library and versions |
| Live mapping | [http://127.0.0.1:8790/admin/maps](http://127.0.0.1:8790/admin/maps) | Select the Mapping tab |
| Manual control | [http://127.0.0.1:8790/admin/control](http://127.0.0.1:8790/admin/control) | Physical command output disabled |
| Navigation | [http://127.0.0.1:8790/admin/control](http://127.0.0.1:8790/admin/control) | Navigation and inspection patrols section |
| Waypoint management | [http://127.0.0.1:8790/admin/maps](http://127.0.0.1:8790/admin/maps) | Map editor tab; requires a genuine imported map |
| Inspection patrol | [http://127.0.0.1:8790/manager/missions](http://127.0.0.1:8790/manager/missions) | Navigation and inspection patrols section; requires a published map |
| Material delivery | [http://127.0.0.1:8790/manager/deliveries](http://127.0.0.1:8790/manager/deliveries) | Material requests, plans and delivery history |
| Mission history | [http://127.0.0.1:8790/manager/missions](http://127.0.0.1:8790/manager/missions) | All statuses or select a status |

## Jetson transfer

Strict host verification matched the supplied ED25519 identity at `bit@192.0.2.55`. Fingerprint: `SHA256:ddQP7pSVL4HIlVvlnsV9Wm4OeX89tlGMlwbITdFtbko`. Both SSH and SFTP rejected the currently available noninteractive authentication. The offered agent public key matches the earlier transfer public-key fingerprint, but the remote server did not accept it. The earlier verified transfer receipt records a masked password-authenticated temporary session that was explicitly closed, no saved password, and removal of its temporary prompt helper. Its multiplex socket is absent. This does not show a changed password, failed TLS connection, or broken restricted tunnel. No password guessing, authentication weakening, credential printing or restricted-account repurposing occurred.

**No direct transfer or remote checksums are claimed.** Authorised fallback package: `[operator-local-path]`.

SHA-256: `991a2a1c735824d887cae0e15bb1f17a592fa6df00412d5583abff3d6858632d`.

All 15 archive members passed ZIP integrity checks, and every payload matched the internal SHA256SUMS. The four requested root files are included along with focused deployed OpenAPI for 12 paths, supporting mapping schemas, a handoff README and validation status. No private runtime, credentials, private keys or operational databases are included. Use an already trusted authenticated transfer session, or separately authorise this laptop public key for bit file transfer; preserve the forwarding-only account. Intended remote targets remain `[operator-local-path]` plus each requested filename, not verified destinations.

## Remaining integration blockers

1. Valid file-transfer authentication or an existing trusted session is needed for actual Jetson handoff delivery and remote SHA-256 confirmation.
2. The reported 19-map library is absent from the operational inventory; verified artifacts and legitimate map/floor associations are needed.
3. The inbound mapping capability is not provisioned on the operational identity. No publishing authority was silently expanded.
4. Actual ROS mapping lifecycle, map-frame transforms/localization, planner paths/feedback, zone enforcement and controller commissioning remain unverified. Physical execution remains disabled.
