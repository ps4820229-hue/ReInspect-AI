# Hardware commissioning requirements

Physical dispatch and live control remain disabled in this release. Preparing a desktop distribution or submission archive does not authorise movement, change hardware services or commission an AMR.

## Implemented software boundary

The backend supports authenticated, property-scoped passive telemetry, bounded LiDAR scan reception, localization reports, camera signaling/frame metadata and inspection evidence through the existing v1 and additive v2 contracts. Accepting a physical-source record is a software permission decision; it does not establish that a sensor, clock or robot has been independently verified. The offline fleet adapter still refuses physical connection and dispatch. Local application startup binds to loopback and does not start ROS, camera acquisition, inference, navigation, PLC or motor services.

Unknown pose, floor, map, orientation, battery, camera FPS and sensor measurements stay unknown. Camera transmission requires an explicit authorised viewing request and qualified publisher; local inference is owned by the Jetson pipeline. This release contains no Intel RealSense dependency.

## Commissioning evidence required separately

The responsible hardware team must establish the actual drive controller and native transport contract, independent stop and emergency-stop functions, safe power/charging arrangements, payload and restraint limits, map/frame calibration, localization quality and failure handling. Verify camera identity/orientation, single shared acquisition, capture-clock provenance, privacy masks, real outgoing frame timestamps and stale-frame rejection. Verify LiDAR frame/extrinsic calibration, bounded fresh scans and explicit permission for spatial registration and publishing.

Record authorised operators, property policies and commissioning results before any separately reviewed bridge is allowed to execute movement. Verify command admission, acknowledgement, completion and safe stop behavior with the manufacturer or qualified integrator. A queued mission, camera session or received scan is not proof of robot execution.

## Release verification scope

Competition preparation uses isolated storage and software fixtures. Current measured software outcomes belong to [release validation](docs/release/RELEASE_VALIDATION.md). Codex 1 independently owns current Jetson connectivity and hardware-side work. This release task does not inspect or change that active connection and does not claim physical commissioning, real camera performance, AI accuracy, navigation performance or hardware safety certification.
