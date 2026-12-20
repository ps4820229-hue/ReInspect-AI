# Hardware and AI integration contract

## Boundaries

This release makes no hardware connection and publishes no motion command. The production manager uses inventory/configuration records only. Physical dispatch and live-connection flags are forced false; attempts to enable them refuse application startup. The original industrial project and Jetson services are not modified.

Hardware specified by the user: Jetson Orin Nano 8 GB, Intel RealSense camera, Arduino Mega 2560, Cytron MDD20A, encoder geared DC motors, RPLIDAR 2D and USB serial controller communication. These are declared architecture facts. Battery sensors, cleaning mechanisms and additional installed devices are not assumed.

## Shared machine-readable interfaces

- `shared/contracts/openapi.json`: authenticated REST routes, including manager extensions.
- `robot-telemetry.schema.json`: robot/map identity, timestamp, nullable pose/battery/charging, connection, operation, mission and capability fields.
- `inspection-event.schema.json`: stable event ID, source provenance, property/robot/checkpoint/map revision, capture session/time, evidence reference, category, optional actual model class, confidence, pose/object location and calibration/viewpoint/visibility claims.
- `camera-service-manifest.schema.json`: actual deployed model version/classes/orientations and declared box/depth output support. Schema only; no registry endpoint is implemented.
- `mission.schema.json`, `verification.schema.json`, `websocket-events.json`: existing lifecycle and update contracts.
- `REINSPECT_SHARED_CONTRACT_V1.zip`: portable handoff for Codex 1. Read `shared/contracts/MANAGER_CAMERA_HANDOFF.md` first.

The optional `bounding_boxes` list uses original-image normalised top-left x/y/width/height, with actual label and nullable confidence per box. Boxes must fit within [0,1]. A false/absent detection cannot include positive boxes. Missing boxes produce no overlay. Existing event payloads without boxes retain their original hash behavior for retries. The API's maintenance taxonomy is not a claim that a deployed model supports those categories.

## Coordinate convention

ROS world coordinates are metres in the map frame. YAML origin is `[origin_x, origin_y, yaw_radians]`, resolution is metres per pixel, and image row zero is the top. The existing standard projection is reused:

```
dx = world_x - origin_x; dy = world_y - origin_y
pixel_x = (cos(yaw)*dx + sin(yaw)*dy) / resolution
pixel_y = image_height - (-sin(yaw)*dx + cos(yaw)*dy) / resolution
```

Uploaded YAML uses safe parsing, finite origin/resolution and ordered free/occupied thresholds. YAML image paths are never read or fetched. Map revisions change on upload; pending/active requests prevent replacement. Configured checkpoints, zones and docks are not live measurements. Robot markers require physical provenance, online state, non-null pose and a fresh timestamp; stale positions are hidden. Planned paths are blue; stored completed paths are grey. A live travelled-path receiver remains outstanding.

## Read-only telemetry receiver requirements

Future integration must track backend, fleet, robot heartbeat, camera, inference, LiDAR, controller, navigation and battery independently, each with source timestamp and stale timeout. Null/unknown means unavailable. CPU/GPU/RAM, temperature, network, serial status, depth stream, voltage and inference latency must come from measured payloads with documented units and source. No pose extrapolation, generated batteries or fabricated completion is permitted. Validate robot/property/map revision and the authenticated service scope before storing data. Do not infer cleaning from route traversal.

## Required from Codex 1

Actual model artifact/version and supported class IDs; category mapping; original image/rotation/box conventions; image/depth timestamps; clock synchronisation; camera orientations; inference latency semantics; depth availability; calibration identifier/validity; evidence transport limits; capture session and completed-mission correlation; service health/fault messages; retry/idempotency behavior; TLS/authentication/deployment endpoint. No secrets should be placed in manager connection forms or the shared ZIP.

## Current receiver behavior

The preserved development service can accept validated recorded evidence/events via its existing integration identity. The clean production manager intentionally refuses ingestion until model registration/commissioning: 403 for physical/simulated events; 409 for recorded events. Service identity provisioning and the production model registry/receiver are remaining backend work. The manager-facing review, link/create-work-order, evidence comparison and explicit closure flows were tested with clearly synthetic isolated fixtures, not camera output.
