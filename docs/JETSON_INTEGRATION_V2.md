# Jetson integration v2

This is an additive receiver for the existing ReInspect ecosystem. Read `CODEX1_CONNECTION_REPLY.md` first for the actual connection state. Contract examples are placeholders, not hardware inventory. The receiving server never opens the camera or LiDAR, never commands a motor and never establishes physical commissioning readiness from incoming reports.

## Compatibility

All existing `/api/v1` operations, authentication and permission helpers remain available. Existing strict camera request models and the reference publisher sources are unchanged. The only existing telemetry input extension is optional nullable `ai_inspection_fps`; omitting it preserves historical retry fingerprints. The camera evidence receiver also recognizes an exactly associated fresh frame from its bounded v2 metadata ring without changing the v1 request schema.

`shared/contracts/openapi.json` contains all current operations. Versioned JSON schemas live in `shared/contracts/v2/`. Exact pre-integration OpenAPI and freeze snapshots remain in `shared/contracts/compatibility/`. Regression tests compare every old operation, schema component and authentication definition, with only the optional FPS component extension allowed. The previously implemented administrator diagnostics projection is explicitly retained despite its omission from the older frozen export.

## Connection order

1. Verify the application's public CA and SSH host-key fingerprints independently. Use the private TLS endpoint and the scoped identity; never disable certificate or host-key checks. No anonymous camera or sensor URL is provided.
2. Configure the dedicated SSH forwarding account with Codex 1's actual public key. The supplied template is a reference; this laptop has now activated the reviewed restricted account. Other installations must review and activate their own policy. An SSH local forward carries HTTPS/signaling only; establish and verify a private browser-to-Jetson ICE media route separately.
3. Obtain the real property, floor, registered physical robot, device and publisher identity IDs. Do not substitute the isolated browser/test fixtures. Have the administrator explicitly bind that device to its integration identity, selected capabilities and expiry in Equipment diagnostics → Device publishing permissions.
4. Use existing `POST /api/v1/auth/login` and `POST /api/v1/auth/logout` for the dedicated integration identity. Keep credentials and bearer values exclusively in protected runtime storage, outside commands, URLs, logs, Git and handoffs. Existing account/session expiry and revocation remain effective.
5. Send real device health through the existing v1 endpoint, or prefer the explicitly device-bound v2 receiver below. Check source timestamps and actual completed AI inspection rate independently of the heartbeat.
6. Enable each additional capability only when its corresponding local acquisition and authorization are ready. A network connection or device binding alone does not authorize inspection capture or live viewing.

## Route summary

| Capability | Receiver or reader | Authority and effect |
|---|---|---|
| Existing authentication | `/api/v1/auth/login`, `/api/v1/auth/logout` | Existing session mechanism unchanged |
| Device permissions | `GET/POST /api/v2/admin/integration-bindings`, `PUT /api/v2/admin/integration-bindings/{binding_id}` | Property-scoped administrator; explicit capabilities, stable identity, expiry, reason and revision-protected updates |
| Health and measured AI rate | `POST /api/v2/integrations/device-telemetry` | Device binding with `device_telemetry`; existing v1 payload plus optional measured FPS |
| Raw laser scan | `POST /api/v2/integrations/lidar-scans` | Device binding with `lidar_scan`; raw polar sensor-frame data only |
| Localization compatibility | `POST /api/v2/integrations/localization-reports` | Device binding with `localization_report`; exact floor/map revision, read-only publisher report |
| Sensor diagnostics | `GET /api/v2/robots/{robot_id}/sensors/lidar` or `/localization` | Scoped administrator/manager; no resident/worker/integration read access |
| Camera lifecycle | Existing `/api/v1/camera/...` | Existing policy, viewer grant, explicit demand, expiry, privacy and signaling gates |
| Exact outgoing frame metadata | `POST /api/v2/camera/publisher/sessions/{session_id}/frames` | Existing authorized publisher/session; boot-bound actual outgoing RTP identities |
| Bounded camera metadata reader | `GET /api/v2/camera/sessions/{session_id}/frames` | Existing session owner, administrator/manager; cursor and bounded long-poll |
| Inspection authorization | `GET/POST /api/v2/manager/passive-inspection-sessions`, `DELETE /api/v2/manager/passive-inspection-sessions/{session_id}` | Manager explicitly authorizes reviewed area, device, privacy and bounded duration |
| Eligible inspection devices | `GET /api/v2/manager/passive-devices` | Property-scoped manager |
| Physical AI observation | `POST /api/v2/integrations/passive-observations` | Explicit `passive_ai` binding plus active manager authorization |
| Associated private evidence | `POST /api/v2/integrations/passive-evidence` | Explicit `passive_evidence` capability plus same active inspection authorization; multipart metadata/image |
| Human review | `GET /api/v2/manager/passive-observations`, `POST /api/v2/manager/passive-observations/{observation_id}/review` | Property-scoped manager, explicit review reason; no automatic ticket transition |
| Private evidence retrieval | `GET /api/v2/manager/passive-evidence/{evidence_id}/file` | Authenticated scoped manager; no public file URL |

An administrator binding expires within 30 days. Its device identity, property, robot and publisher cannot be silently reassigned. Capability/active/expiry updates require the current revision; they invalidate prior passive inspection authorizations. Refresh after HTTP 409 rather than overwriting another administrator's update. Existing v1 authority is preserved for legacy clients; v2 requirements do not retroactively grant or revoke legacy capabilities.

## Sensor and localization contract

See `SENSOR_INTEGRATION_V2.md`. Upload 2–5 Hz diagnostic scans initially, not an unrestricted ROS stream. Maximum 4,096 samples/128 KiB, with invalid ranges represented by null. Stable device, unique boot/event identities, monotonic sequence and capture timestamps prevent replay or reassignment. Only 64 bulk scan/pose payloads per stream are retained; compact receipts remain for idempotency. Receive-time and source-time measurements stay separate. Source clock synchronization is a publisher claim with reported uncertainty, not an independently attested fact.

Raw scans render only as fresh sensor-frame diagnostics. Localization reports never overwrite the robot pose or map, do not feed the map-aligned renderer and do not certify TF or navigation. Existing v1 map/storage contracts remain authoritative for compatible verified map data; no unverified transform is promoted into that interface. World privacy zones requiring independently verified localization continue to block captures.

## Camera and verified frame identity

See `CAMERA_METADATA_V2.md`. Use the FINGERS USB camera through Codex 1's single shared acquisition/inference pipeline; no RealSense dependency or second acquisition loop is introduced here. Keep local inference independent of video demand. Dashboard mounting does not request video. The existing explicitly authorized viewing lifecycle controls first/last viewer transmission and bounded server cleanup.

The v2 metadata batch must contain the actual outgoing RTP timestamp including sender offset, the boot ID, capture time and monotonic publisher sequence. The shared viewer correlates it with the current decoded browser frame. An unrelated latest frame can never qualify an overlay/evidence capture. Fresh browser capture-time proof remains a limited fallback without unrelated overlays. Stale, ambiguous, frozen or missing timing is hidden/fails closed. Matching timestamps verifies association and consistency; physical clock accuracy and camera acquisition timestamps still require Jetson acceptance testing. No software test is represented as verified hardware timing.

## Passive AI evidence

See `PASSIVE_AI_V2.md` for payloads, typed receipts and multipart fields. AI publishing is separate from live viewing: stopping video never revokes an otherwise valid local inspection authorization or stops local inference. Captures require explicit bounded manager authority even when an integration user is authenticated. Unknown checkpoint/map/orientation stays unknown. The evidence receiver checks immutable event/frame/model/image identity, sanitizes bounded JPEG/PNG data and protects retrieval. Images are inspection captures, not a fabricated live feed. No continuous video recording or upload is added.

The receiving review queue never confirms a defect, dispatches a mission or closes a work order automatically. Evidence associated with expired/revoked or changed authority fails closed. There is no hardware-backed TF/privacy verification registry at this boundary; supported capture currently requires an explicitly reviewed unlocalized area with no world-space privacy zones.

## Migrations and rollback

New reversible migrations form a linear chain after `c126d1900012`:

- `c126d2000013`: device capability bindings.
- `c126d2000014`: sensor streams, boot tombstones and packet receipts.
- `c126d2000015`: passive inspection sessions, observations and evidence metadata.

Back up the database **and runtime storage** before deployment. Stop the selected runtime using its existing startup configuration, run `.venv/bin/alembic -c backend/alembic.ini upgrade head` with the same `REINSPECT_RUNTIME`/`DATABASE_URL`, then start via `./scripts/start-local.sh`. See `DEPLOYMENT.md` for the explicit runtime selection and safe startup checks. The TLS proxy is optional and independently managed.

For rollback, stop the backend and publisher, archive new v2 history/private evidence if required, downgrade to `c126d1900012` with the same environment, and restore the `jetson-integration-start-20261220` source checkpoint (or its deployment backup). Downgrade intentionally removes only the seven new integration tables. Existing users, credentials, memberships, sessions, floor/maps, work orders, v1 health and mission records remain intact. Camera v2 transient JSON keys are ignored by the previous source; camera sessions must be stopped before rollback. Do not run the new source against a downgraded schema.

`tests/test_jetson_migrations_v2.py` actually upgrades, populates, downgrades and re-upgrades a copied database while comparing every old table's rows, columns, indexes and constraints, and checking foreign keys. Final regression and deployment results are recorded in `JETSON_INTEGRATION_V2_TEST_RESULTS.md`.

## Outstanding physical acceptance

Codex 1 must verify actual tunnel access, scope/expiry/revocation, device inventory, USB acquisition, measured clock uncertainty, outgoing RTP instrumentation, private ICE routing, multi-viewer first/last demand, navigation/AI priority, physical scan frame provenance, real model/evidence identities and privacy filtering. None enables movement; the existing hardware commissioning protections remain mandatory.

## Actual hardware with unknown spatial assignment

`POST /api/v2/admin/hardware-inventory` registers known physical equipment identity, its dedicated integration principal and owner-reported address without inventing a floor. `GET /api/v2/hardware-inventory?property_id=...` exposes those pending assets only to scoped administrators/managers. Schema: `shared/contracts/v2/hardware-registration.schema.json`. The administrator diagnostics and manager equipment screens display these records separately from operational fleet inventory.

The staging record uses the existing property-scoped management table. It creates no legacy `Robot`/`Floor`, device capability binding, camera grant or inspection session. Floor, map, checkpoint, pose and operational robot ID remain null; camera orientation is UNKNOWN. Publishing permissions are empty, camera policy disabled and network connectivity unverified. The supplied network address is explicitly owner-reported. Unknown spatial data cannot be supplied to this endpoint, and conflicting identity reuse is rejected. This provides a truthful identity record while legacy operational registration still requires a real floor. Once the genuine floor is known, an administrator can register the operational robot and create its explicit v2 binding; staging alone never authorizes ingress.

When that same property completes operational registration under the same equipment identifier, the pending-inventory GET omits its old staging card and the normal fleet record becomes authoritative. The staging record and audit history remain stored. A similarly named asset in another property never reveals that property's data or silently promotes this record; conflicting identities require explicit administrator resolution. Historical staging remains non-operational if its nominated integration principal is later revoked. SQLite registration writes serialize the global identifier/device conflict check so concurrent submissions cannot stage one device twice.
