# Live mapping architecture

The administrator workspace has a persisted preparation layer and an offline map editor. No ROS connection or hardware mapping adapter is configured. Live occupancy data, scan samples, map-frame pose, frequency, duration, frame alignment and odometry remain unavailable or unknown. The application never substitutes inventory coordinates or generated measurements.

## Implemented boundary

`GET /api/v1/admin/mapping/status` returns `source: not_configured`, `connection: disconnected`, null map/scan/pose, null scan frequency, unknown freshness/localization/alignment/odometry, unverified ROS topic names, and a server-owned capability map. Every hardware capability is false in this distribution. Configuring a connection URL does not enable it.

`GET/POST /api/v1/admin/mapping/sessions` lists or prepares a property/floor-scoped record with an optional registered robot and optional available map version. Cross-property and cross-floor associations are rejected. Only one prepared session per floor is permitted, including by a database uniqueness constraint. Preparation does not start mapping, begin a duration clock or invent a resumable SLAM session. `POST /mapping/sessions/{id}/discard` with the current record revision ends preparation; history remains. All administrator APIs require administrator authentication and assigned-property scope.

`start`, `finish`, `resume` and `set_initial_pose` actions return 409 because the configured adapter has no such capabilities. Resident/worker/manager credentials cannot operate this API. UI controls remain unavailable for unsupported operations. Resume requires future verified, compatible SLAM session data and software/robot/frame/map identities, not merely an existing occupancy image.

The map editor supports selecting property/building/floor and saved revision, occupancy images, validated station/checkpoint annotations, map origin/resolution/dimensions, zoom, drag-to-pan and fit-map. Follow-robot is unavailable until a fresh, correctly scoped map-frame pose exists. Mapping panels show the selected recorded scope and disclose unavailable live data. The localization panel preserves its truthful unavailable state.

## ROS 2 producer requirements: verification outstanding

| Logical stream | Expected ROS 2 message type | Names to inspect with Codex 1 |
| --- | --- | --- |
| Laser scan | `sensor_msgs/msg/LaserScan` | `/scan` or actual namespace/remap |
| Occupancy map | `nav_msgs/msg/OccupancyGrid` | `/map` or actual namespace/remap |
| Odometry | `nav_msgs/msg/Odometry` | `/odom` or actual namespace/remap |
| Dynamic transforms | `tf2_msgs/msg/TFMessage` | `/tf` or actual namespace/remap |
| Static transforms | `tf2_msgs/msg/TFMessage` | `/tf_static` or actual namespace/remap |

These are interface requirements, not verified observations from the robot. No topic discovery, serial access, ROS process, Jetson service change or physical operation was performed. Codex 1 must return exact topic names/types, frame graph, clock source, QoS/durability and a recorded sample before integration. `/tf_static` commonly needs transient-local durability; actual publisher settings must be verified.

A future provider must establish map→odom→base→sensor transforms at capture time, reject missing/stale transforms, recompute receipt age using the receiver clock, check property/floor/map revision, and suppress stale or mismatched overlays. ROS OccupancyGrid rows increase upward from the lower-left; this editor stores image rows downward. Convert row `r_ros` to `height-1-r_ros`, and use the yaw-aware cell-center transform. Never relabel laser-frame points as map-frame coordinates.

Existing schemas `shared/contracts/mapping-{map,scan,pose}.schema.json` define the read-only provider envelope. A transport ingestion endpoint and live renderer are deliberately not claimed as integrated. Authentication, event sequencing, replay protection, device-to-property binding and consumer freshness checks must be added and independently reviewed before a future provider is connected. This task does not authorize physical connection.

## Validation

`tests/test_mapping_lifecycle.py` covers preparation, duplicate-floor rejection, scope, immutable lifecycle, absent measurements and all unsupported operation rejections. Existing administrator tests cover rotated origins, unknown/occupied cell rejection, stale revision publication and preservation of historical mission references. See the final consolidated test report for current run results. Browser appearance is verified separately by the root integration task.

## Implemented read-only rendering boundary

`admin-app/src/MapTelemetryScene.tsx` renders the selected stored grid with data-driven canvas pixels and uses `shared/ui/mappingTelemetry.mjs` for defensive overlay projection. It can render an actual fresh occupancy envelope matching the selected geometry, verified map-frame scan samples, a localized pose heading and an explicitly verified robot footprint. It never generates these readings. Production status supplies null envelopes, null robot identity/footprint and unknown frame alignment, so no robot/scan appears.

The snapshot must bind `robot_id` to the selected equipment and declare `frame_alignment: verified` after provider/consumer transform validation. Each map/scan/pose envelope must independently match property, floor, map ID and map revision, carry explicit physical/recorded provenance, connected/fresh state and timezone-aware capture/receive timestamps. The renderer recomputes age and suppresses samples beyond 15 seconds, future capture beyond five-second clock tolerance, stale/mismatched frames/revisions and mixed snapshot provenance. Occupancy replacement additionally requires dimensions/resolution/origin matching the selected revision. Pose requires `localized`. A footprint requires `verified: true`, matching robot identity, `frame_id: base_link` and actual measured finite vertices; it rotates those vertices through the measured pose. Missing footprint does not produce a generic robot rectangle. Recorded pose is labelled recorded. Follow is enabled only when a valid pose exists and turns ineffective immediately after freshness loss.

`MappingFootprint` in `backend/app/mapping_contracts.py` describes measured footprint metadata. This does not add a hardware ingestion endpoint or make producer verification claims authoritative. The future authenticated receiving transport must verify the claims before returning a snapshot. Five Node tests cover rotated projections, true heading, measured footprint, valid fresh grid replacement, null/stale/mismatched scope/frame/identity, future/timezone-less timestamps, provenance mismatch and invalid scan ranges. Rendering and shape math are software-tested; actual ROS acquisition/transform verification remains unverified hardware integration.

The exact aggregate response schema is now `shared/contracts/mapping-snapshot.schema.json`, backed by `MappingSnapshot`. Verified alignment requires `frame_alignment_proof` (evidence ID, current capture timestamp, actual odom/sensor frame names and map/base frame binding). The renderer independently checks wrapper scope/provenance and proof age in addition to each envelope. `mapping-footprint.schema.json` strictly requires boolean true for measurement verification. A contract test validates the actual disconnected HTTP response against this wrapper and rejects fabricated unconfigured measurements or numeric verification flags.
