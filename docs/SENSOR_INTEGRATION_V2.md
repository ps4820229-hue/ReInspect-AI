# Passive sensor integration v2

This extension receives real Jetson sensor reports without opening a hardware
device, issuing robot commands, writing a map, changing the robot pose or
granting commissioning approval. Existing `/api/v1` endpoints remain available.
Raw scans are deliberately separate from the map-aligned mapping renderer.

## Authority and transport

Use the approved private HTTPS connection and the dedicated integration
identity. Authentication is the existing bearer mechanism; no anonymous sensor
URLs exist. An administrator must create an expiring, explicit v2 device
binding for the exact integration user, property, registered robot and stable
device ID. Required capabilities are `lidar_scan` and/or
`localization_report`. A role or property membership alone does not authorize
these new receivers. Revocation, expired authority, disabled users and removed
memberships are checked on every request, including retries.

Only scoped administrators and managers may read the reports. Residents,
workers and integration identities cannot read the sensor viewer endpoints.
The administrator diagnostics and manager equipment screens use the same raw
sensor viewer. Refreshing either screen performs read requests only.

## Raw LASER-frame ingress

`POST /api/v2/integrations/lidar-scans`

Contract: [sensors-raw-lidar.schema.json](../shared/contracts/v2/sensors-raw-lidar.schema.json).

Example shape with placeholders that must be replaced by actual approved IDs:

```json
{
  "schema_version": "2.0",
  "property_id": "REGISTERED_PROPERTY_ID",
  "robot_id": "REGISTERED_ROBOT_ID",
  "device_id": "REGISTERED_DEVICE_ID",
  "event_id": "laser-event-000001",
  "boot_id": "UNIQUE_PROCESS_BOOT_ID",
  "sequence": 1,
  "captured_at": "2026-12-20T12:00:00+00:00",
  "timestamp_basis": "synchronized_utc",
  "clock_uncertainty_ms": 12.0,
  "data_source": "physical",
  "coordinate_frame": "laser",
  "frame_id": "laser_frame",
  "angle_min_rad": -1.0,
  "angle_increment_rad": 0.5,
  "range_min_m": 0.1,
  "range_max_m": 12.0,
  "ranges_m": [1.0, null, 2.0],
  "scan_rate_hz": 5.0,
  "scan_duration_ms": 200.0
}
```

The timestamp above illustrates the format; send the actual capture time.
Angles are radians, distances are metres, and sample index `i` has angle
`angle_min_rad + i * angle_increment_rad`. Values are in the named physical
laser frame. The viewer labels its axes as sensor axes; neither axis is assumed
to be robot forward or a map axis.

- Maximum 4,096 range samples and 128 KiB request bytes. Finite numeric samples
  must lie between the stated minimum and maximum. Preserve invalid, missing,
  out-of-range and non-finite driver samples as JSON `null`; do not replace
  them by zero, maximum range, map points, `NaN` or `Infinity`.
- Positive angular increment; no scan may span more than one revolution.
  Reserved frame names `map`, `odom`, `base_link` and `base_footprint` are
  rejected. Supply the actual laser frame ID; no TF is inferred.
- `scan_rate_hz` is the measured acquisition rate reported by the device.
  `reception_rate_hz` in the response is independently measured from consecutive
  accepted backend receipt times. Neither is a navigation certification.
- The receiver accepts at most 10 new LiDAR packets per second per device.
  Start with a downsampled 2–5 Hz diagnostic upload; local acquisition/inference
  may continue at their independently measured rates. This is not a SLAM
  transport or a replacement for the local ROS sensor pipeline.

## Identity, sequencing, retries and retention

The device ID is durably bound to one property and robot. Use a new random
`boot_id` at publisher process startup, then strictly increasing integer
`sequence` values within that boot. Event IDs must be unique for the stream.
The active boot and highest accepted sequence persist through server restarts.
Retired boot identifiers cannot become active again. Capture timestamps cannot
move backwards, even when a process restarts; restore clock synchronization
before resuming uploads if its clock steps backwards.

An identical event retry is idempotent (`201`, `created: false`) even if a newer
event has since arrived. Reusing an event ID with different content, an older
sequence, a retired boot ID or an incompatible device binding returns `409`.
Rate violations return `429`; wait and send a genuinely newer sample. Exact
idempotent retries are checked before the new-sample rate limiter.

Only the latest 64 bulk payloads are retained per device and report kind.
Older arrays/poses are removed while compact event fingerprints, identifiers,
sequences, boot tombstones and receipt times remain as durable replay receipts.
An old idempotent retry can therefore return `payload: null`. This integration
does not provide a historical full-scan recording service.

## Freshness and clock basis

`captured_at` is the actual aware UTC-compatible source timestamp for the first
sample of the scan (the ROS LaserScan header stamp when applicable), converted
using the stated clock basis rather than replaced by upload time. `received_at` is
assigned by the backend; it never replaces source capture time.
`timestamp_basis` is either `synchronized_utc` or `device_utc_unverified`.
A synchronized report requires a measured `clock_uncertainty_ms`; do not claim
clock synchronization until the Jetson clock has actually been checked.

The receiver rejects new captures older than 60 seconds or more than five
seconds into the future. A view is `fresh` only when the publisher reports a
synchronized clock with uncertainty at most 1,000 ms, capture age is between
-1 and five seconds, and backend receipt age is at most five seconds.
Unverified clocks return `unverified_clock`, regardless of recent arrival.
These are bounded timestamp consistency checks, not independent attestation of
the Jetson clock. The viewer displays the reported uncertainty and basis.

`GET /api/v2/robots/{robot_id}/sensors/lidar` returns the latest packet per
device, evaluated ages and freshness. The browser polls once a second and
also expires scan points locally between responses. Failed requests, stale
captures and unverified source clocks clear the point plot. Last known capture
and receipt times remain labeled; stale points never remain displayed as a
current scan. No scan or rate is fabricated when hardware is absent.

## Read-only localization reports

`POST /api/v2/integrations/localization-reports`

`GET /api/v2/robots/{robot_id}/sensors/localization`

Contract: [sensors-localization.schema.json](../shared/contracts/v2/sensors-localization.schema.json).

The same identity, event, boot, sequence, source timestamp, byte and replay
rules apply; maximum new-report rate is 5 Hz. Required spatial references are
`frame_id: "map"`, `floor_id`, `map_id` and `map_revision`, and must match the
registered robot's current floor exactly. Unknown spatial data belongs in an
unlocalized passive AI event, not an invented localization report.

`localization_state` accepts `localized`, `localizing`, `lost` or `unavailable`.
An optional `pose` uses the existing map-frame pose shape and is permitted only
for a `localized` report. `transform_status` is `unknown`, `unverified` or
`reported_verified`; the last value requires both `transform_id` and
`calibration_id` provenance. Those are publisher claims for review, not server
verification. Every response explicitly returns `map_alignment_verified:
false` and `physical_execution_enabled: false`.

There is currently no independent verified TF/calibration commissioning
registry at this receiving boundary. Reports therefore do not feed the
map-aligned scan renderer, update stored robot coordinates or establish
localization/navigation readiness. World-space privacy requiring verified
localization must continue to fail closed. Raw laser reception does not
establish a laser-to-base or base-to-map transform.

## Complete AI inspection rate

The existing `POST /api/v1/integrations/device-telemetry` now accepts the
optional nullable `ai_inspection_fps` measurement (0–240 FPS). An explicitly
device-bound alternative is `POST /api/v2/integrations/device-telemetry`, using
the same payload and the `device_telemetry` capability. Old clients may omit
the new key; their original event fingerprints and idempotent retries are
preserved.

Send a measured completed-inspections-per-second window, not camera FPS, model
theoretical throughput or `1000 / inference_latency_ms`. Associate it with
`ai_last_inference_at`. Existing AI inference freshness is evaluated separately
from service heartbeat. `current_ai_inspection_fps` is returned only when both
heartbeat and inference timestamp are fresh under the existing 60-second AI
health window; otherwise it is `null`. The raw reported rate remains in the
historical report, labeled by its timestamps. Administrator and manager
equipment interfaces show the current measurement or its unavailable state.

## Migration and regression scope

Migration `c126d2000014` adds three independent sensor tables after the v2
device-authority migration. Its downgrade drops only those three new tables;
export sensor history before downgrade if it must be retained. No existing
robot, floor, map, user, session, membership, mission or v1 telemetry row is
altered. Tests in `tests/test_integration_sensors_v2.py` exercise raw ranges,
timestamp gating, bounded storage, idempotency, sequence/boot replay, all
relevant access boundaries, map compatibility and legacy telemetry retries in
disposable storage. Hardware acceptance is a separate Jetson commissioning
step, and remains outstanding.
