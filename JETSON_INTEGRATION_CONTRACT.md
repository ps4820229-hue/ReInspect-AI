# Codex 1 integration handoff — 1.0

This handoff separates currently accepted application messages from future hardware interfaces. It does not authorize physical motion, firmware changes, serial access, ROS publication or alteration of Jetson services. The Arduino communication fault remains unresolved. Physical command output remains disabled in every interface defined here.

## Current origin and authentication

The local application origin is `http://127.0.0.1:8790`. Loopback refers to the ReInspect computer; it is not a reachable address from Codex 1's other computer. An authenticated, encrypted network transport requires an explicitly configured deployment and is not opened by this work.

For existing device-health and inspection ingestion, provision a dedicated `integration` account using `scripts/provision-integration.py`. Its active membership must match each event's property. Log in at `POST /api/v1/auth/login` using the separately provisioned identifier/password; send the returned opaque token in `Authorization: Bearer …`, never a URL. Credentials are not included in source or contract archives. Reauthenticate after 401; never borrow manager, resident, worker or administrator credentials for a publisher.

Administrator control endpoints separately require an active `admin` bearer session, property scope and explicit per-robot operator grant. A grant cannot commission hardware or authorize a live transport. Browser and integration sessions are different identities and cannot substitute for each other.

## Implemented receiving boundaries

| Endpoint | Schema / meaning |
| --- | --- |
| POST `/api/v1/integrations/device-telemetry` | `device-health-telemetry.schema.json`; passive measured health only; see `CODEX1_TELEMETRY_HANDOFF.md` |
| POST `/api/v1/observations` | `inspection-event.schema.json`; observation/evidence ingestion, subject to the existing event authorization and physical-source restrictions |
| GET `/api/v1/admin/mapping/status` | Capability truth: disconnected hardware, unavailable pose/scan/frame alignment; see `LIVE_MAPPING_ARCHITECTURE.md` |
| `/api/v1/admin/control/*` | Isolated memory adapter only; not a Jetson control API |

The exact current endpoint names and schemas are in `shared/contracts/openapi.json`. Do not send mapping envelopes or hardware readiness events to health/inspection ingestion. Delivery transition ingestion remains restricted; it is not enabled by posting health or inspection messages.

## Exact isolated-control API

Request JSON rejects extra keys, nonfinite numbers and untyped boolean substitutes. IDs are existing property-scoped inventory/account identities. Responses never return bearer tokens or physical addresses.

`GET /api/v1/admin/control/robots` returns `robots`, `isolated_fixture_configuration_allowed` and literal-false `physical_command_output_enabled`, `physical_dispatch_enabled`, `allow_live_connection`. Each robot includes `id`, `name`, `property_id`, `floor_id`, `operational_mode`, `connection_status`, `control_available`, a nullable restriction, own operator grant, session occupancy and capability booleans. Camera, scan, pose and occupancy grid remain null; physical emergency-stop status is `unknown`.

`PUT /robots/{robot_id}/grants/{operator_id}` under that prefix accepts `{"enabled":true,"expires_at":"<timezone-aware-RFC3339>"}`. Enabled expiry must be in the future and within eight hours. The operator must be an active administrator with this property's membership. Revoke with `enabled:false`; revocation immediately zeroes/releases any owned lease. The UI explicitly grants one hour. Stored grants record the actor and expiry but do not confer physical authority.

`POST /robots/{robot_id}/fixture-commissioning` accepts the strict fields `fixture_only:true`, `evidence_reference` (8–200 characters), `controller_watchdog_verified:true`, and `communication_loss_stop_verified:true`. It is available only for explicitly labelled isolated fixtures in an opted-in, non-production process. Physical inventory returns 403. The result is `isolated_fixture_validated` and `physical_commissioning_status:unknown`; it is never a hardware readiness attestation.

`POST /robots/{robot_id}/sessions` accepts no command fields and acquires stopped, exclusive ownership. The successful 201 response conforms to `control-state.schema.json`. It includes session handle `id`, `robot_id`, `owner_id`, `active`, `last_sequence`, `hold_generation`, `expires_in_seconds`, requested `linear_mps`/`angular_rps`, stop reasons, adapter `isolated_memory_only`, physical output false, physical emergency stop unknown, `server_watchdog_ms:650` and `controller_watchdog_ms:250`. Another operator can see occupancy but never the owner's session handle. A server-managed process lock also rejects acquisition by another server worker; use the supplied single-worker startup scripts.

`POST /sessions/{session_id}/command` accepts exactly:

```json
{
  "sequence": 1,
  "hold_generation": 0,
  "sent_at_ms": 1797724800000.0,
  "hold_enabled": false,
  "linear_mps": 0.0,
  "angular_rps": 0.0
}
```

The timestamp above is an illustrative shape and must be replaced with the current client UTC epoch milliseconds. Sequence is a positive integer strictly greater than the previous accepted sequence. `hold_generation` must equal the current response fence. Command age is 0–500 ms; future timestamps reject. Linear bounds are ±0.20 m/s; angular bounds ±0.50 rad/s. Translation and rotation cannot both be nonzero. `hold_enabled:false` always produces zero. No JSON value is forwarded to physical equipment.

`POST /sessions/{session_id}/stop` accepts `reason` and `release` (default false). Reasons are `browser_stop`, `key_release`, `hold_released`, `focus_loss`, `visibility_loss`, `connection_loss`, `exit_manual`, `pointer_release`, `component_unmount`. Stop advances `hold_generation`, zeroes requested speeds, optionally releases ownership and returns the updated state. A packet captured before the stop cannot re-arm afterward. Every accepted heartbeat is bounded by the original 60-second lease deadline; session renewal requires a new explicit acquisition.

Client behavior: abort stalled command/stop requests after 450 ms and send accepted heartbeat requests at 100 ms while visible, focused, connected and owning a lease. Clear held input before sending stop. Never queue motion during outages or replay it on reconnect. Reacquire after expiry; do not auto-reacquire ownership. The server independently validates original authentication session expiry/revocation, operator grant/property membership, commissioning and autonomous conflicts. Its 650 ms communication timeout and the separate memory controller's 250 ms deadline do not depend on browser stop delivery.

## Required future read-only hardware events

`shared/contracts/hardware-control-status.schema.json` defines the **not-yet-ingested** status envelope. It requires `schema_version:"1.0"`, immutable `event_id`, `event_type`, existing `robot_id`, stable `device_id`, `property_id`, actual timezone-aware `captured_at`, nonnegative monotonically increasing `sequence`, and `source:"physical"|"recorded"`. Event types are:

- `controller.readiness`
- `controller.connection_lost`
- `controller.watchdog_stop`
- `physical_estop.changed`
- `operational_mode.changed`
- `commissioning.changed`

Nullable measured fields are `controller_connected`, `controller_watchdog_healthy`, `communication_watchdog_healthy`, measured linear/angular speed. `physical_emergency_stop` is `engaged|released|unknown`; `commissioning_status` is `unknown|blocked|verified`; commissioning evidence identity is nullable; operational mode is `manual|autonomous|idle|unknown`. `physical_command_output_enabled` and `allow_live_connection` remain literal false. Unknown is never converted to released, ready or commissioned.

There is **no POST endpoint** for this envelope in the current release. A future reviewed consumer must authenticate the device/property/robot binding; enforce monotonic per-device sequence, event idempotency, receiver-computed timestamp age and future skew; persist event provenance; reject replay conflicts; invalidate readiness on disconnection/expired measurements; and require independent, bounded commissioning evidence. Receiving `verified` or `released` is not by itself motion permission. Neither this schema nor a healthy Arduino report bypasses the unresolved controller fault or physical dispatch restriction.

## ROS 2 interfaces requiring on-device verification

| Logical input | Expected ROS message type to verify | Required evidence |
| --- | --- | --- |
| Scan | `sensor_msgs/msg/LaserScan` | Actual topic/remap, laser frame, timestamps, angle/range units, QoS, sensor extrinsics and measured frequency |
| Occupancy | `nav_msgs/msg/OccupancyGrid` | Actual topic, map frame, dimensions, resolution, origin, encoding, map revision and publication timestamp |
| Odometry | `nav_msgs/msg/Odometry` | Actual topic, parent/child frames, timebase, covariance and validity |
| Dynamic transforms | `tf2_msgs/msg/TFMessage` | Actual `/tf` remap, complete time-aligned map→odom→base→sensor chain and bounded transform age |
| Static transforms | `tf2_msgs/msg/TFMessage` | Actual `/tf_static` remap, transient-local/QoS configuration and calibrated sensor extrinsics |

`/scan`, `/map`, `/odom`, `/tf`, `/tf_static` are requested logical names, **not verified active device topics**. Codex 1 must supply a recorded topic/type/QoS listing, frame graph and representative messages. No ROS discovery was performed here. Do not assume SLAM node/service names, command velocity topics, motor polarity, driver availability or map resume compatibility.

Mapping envelopes are `mapping-{map,scan,pose}.schema.json` and documented in `CODEX1_MAPPING_HANDOFF.md`. Image rows are top-down, grid origin is the outside bottom-left corner in map metres, yaw is radians, stations use cell centres and exact immutable map revision. Scan samples must carry a verified map-frame sensor origin; an untranslated laser frame cannot be relabelled map. Unavailable transforms mean null overlay, not invented points or pose. A PGM/YAML pair is an occupancy export, not serialized SLAM state; compatible session resume requires actual SLAM format/version evidence.

## Integration acceptance before any future physical capability

Codex 1 should return existing measured health/inspection samples against the current accepted schemas and provide recorded map/scan/pose/status messages, exact identity/frame/time mappings and measured watchdog/physical-stop behavior. Interoperability must first run against disposable storage and a no-I/O transport. A later separately authorized hardware phase must review the unresolved Arduino fault, commissioning evidence, exclusive authority, autonomous/manual arbitration, independent controller shutdown and physical emergency stop. This release supplies no path to enable that phase.
