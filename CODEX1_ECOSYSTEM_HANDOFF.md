# Codex 1 — ecosystem integration handoff

Contract version: 1.0. Current software migration: `c126d1900012`. This document is the entry point for the separately developed camera/Jetson project. It supplies interfaces; it does not authorize hardware work. The unresolved Arduino communication fault remains a commissioning blocker. ReInspect never opens serial ports, changes Jetson services, discovers ROS topics or sends motor/navigation commands.

## Portable handoff

`REINSPECT_SHARED_CONTRACT_V1.zip` contains the current OpenAPI, JSON Schemas, existing inspection publisher example and detailed mapping/control/telemetry documents. It contains no passwords, session tokens, customer database, physical robot address or dependency on the original industrial project. The full source ZIP contains the four applications and migrations as well.

Use the exact existing IDs issued by ReInspect for `property_id`, `floor_id`, `robot_id`, `map_id`, `map_revision`, `mission_id`, `checkpoint_id` and evidence. A new active map revision never relabels an old capture/mission. Keep each event's immutable identity and provenance. Independent worker replenishment legitimately has no ticket or assignment; do not create a complaint to correlate it.

## Authentication and implemented endpoints

Provision a dedicated `integration` identity with `scripts/provision-integration.py` and an explicit active property membership. An operator supplies its credentials separately. `POST /api/v1/auth/login` returns an opaque bearer token; place it only in the Authorization header. Token expiry/revocation requires reauthentication. Publishers must not use administrator/manager/resident/worker sessions. Every ingress independently checks role, property, stable device/robot binding and event correlation.

| Contract | Current receiving boundary | Result / restriction |
|---|---|---|
| `device-health-telemetry.schema.json` | `POST /api/v1/integrations/device-telemetry` | Passive measured component health. Null stays unavailable; it never authorizes motion or updates a robot pose. Provision device bindings before publication. |
| `inspection-event.schema.json` | `POST /api/v1/observations` | Existing inspection/evidence lifecycle; physical-source capture ingestion remains rejected in this build. Recorded fixtures test software correlation only. |
| `delivery-fleet-event.schema.json` | `POST /api/v1/integrations/delivery-events` | Defined endpoint returns 403 in this build. Isolated tests call the no-I/O transition service directly with explicit fixture authority. |
| `mapping-snapshot.schema.json` | `GET /api/v1/admin/mapping/status` | Current response is a disconnected capability snapshot. There is no mapping POST ingestion route. |
| `hardware-control-status.schema.json` | No current ingestion endpoint | Future read-only readiness/physical-stop event contract, not motion permission. |
| `control-*.schema.json` | `/api/v1/admin/control/*` | Administrator + explicit operator grant + isolated fixture commissioning. In-memory only; never a Jetson transport. |
| `workflow-schedule.schema.json` | `/api/v1/manager/workflow-schedules` | Manager request planning. Finite occurrences await review and preserve map revision; no dispatch. |
| `supplies-request.schema.json` | `POST /api/v1/worker/supplies` | Worker-scope supply requests, manager approval and existing delivery records. |

`http://127.0.0.1:8790` is loopback on the ReInspect computer. Codex 1's other computer cannot reach it directly. This audit creates no network listener beyond loopback, tunnel, remote publication or new shared credentials. A future authorised deployment must establish the network boundary separately.

## Timestamps and idempotency

Follow the exact generated schema for each message. Inspection and mapping timestamps are timezone-aware RFC3339 values; device-health capture timestamps and event sequences follow `CODEX1_TELEMETRY_HANDOFF.md`. Do not invent host/sensor timestamps, relabel recorded events as physical or convert unmeasured values to zero. The future receiver must calculate freshness from its own receive clock and reject replay conflicts, stale/future events and incomplete binding proof. Mapping rendering also independently expires capture/receive and transform proof after 15 seconds; a producer's `fresh` label alone is insufficient.

Inspection event IDs are immutable; same-ID changed payload conflicts. Supply/schedule creation uses a user-scoped idempotency key and rejects changed content under the same key. Delivery events must reference that delivery's actual mission, robot, timestamps and stage. Each cargo leg/trip requires a distinct loading event and authenticated recipient confirmation. A previous loading/receipt cannot satisfy the next trip. Failed or discrepant trips pause repetition. Cancelling future occurrences retains completed records and the current occurrence's confirmation path.

## Mapping and ROS evidence required from Codex 1

The required logical interfaces are `/scan` (`sensor_msgs/msg/LaserScan`), `/map` (`nav_msgs/msg/OccupancyGrid`), `/odom` (`nav_msgs/msg/Odometry`), `/tf` and `/tf_static` (`tf2_msgs/msg/TFMessage`). These names/types are expectations to verify, **not discovered active topics**. Supply a recorded on-device topic/type/QoS listing, frame graph, clock source and representative messages. Verify all remaps, scan frequency and extrinsics. Do not assume a SLAM node, service, save path or serialization format.

The aggregate `MappingSnapshot` binds all data to one robot/property/floor/map/revision and source. A verified alignment includes `FrameAlignmentProof`: evidence identity, current transform timestamp and explicit map/odom/base/sensor frames. `ReadOnlyScan` includes a verified map-frame sensor origin, angular bounds/increment, physical range limits and measured nullable ranges. Raw laser-frame points must first be transformed through verified, time-aligned TF. Missing transforms mean no overlay. A measured verified base-link footprint is separate metadata. Pose, heading and grid are never synthesized.

Map origin is the outside bottom-left grid corner in map metres, image rows are top-down, yaw is radians and annotation positions are cell centres. PGM/YAML exports preserve occupancy classification, resolution, origin, dimensions and annotations. A PGM/YAML pair does not contain resumable SLAM session state; resume requires the actual provider's compatible serialized format/version.

## Independent control and hardware acceptance

The exact operator commands, stop reasons, sequence/hold-generation fencing, 500 ms maximum command age, 60-second lease, 450 ms client request timeout, 650 ms server watchdog and independent 250 ms memory-controller watchdog are in `JETSON_INTEGRATION_CONTRACT.md`. They are isolated software values and cannot establish safe braking times for the real AMR. Actual hardware deadlines must be independently verified against the real controller and motion envelope.

Required future measured events include controller readiness/connection loss/watchdog stop, physical emergency-stop changes, operational mode and commissioning changes. Unknown emergency-stop status remains unknown, never “released”. Browser Stop is an application request and cannot replace a physical emergency stop. Receiving healthy/readiness messages never bypasses operator ownership, commissioning, approval or physical interlocks.

Return recorded, schema-valid samples for interoperability testing first. Keep real hardware operation disabled until a separately authorised hardware commissioning phase resolves the Arduino issue and verifies controller stop behavior, exclusive manual/autonomous authority, authenticated transport and physical emergency stop. Current software tests and their limitations are in `END_TO_END_TEST_RESULTS.md`.
