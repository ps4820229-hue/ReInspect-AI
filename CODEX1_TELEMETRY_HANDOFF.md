# Codex 1: inbound device health telemetry

This contract connects an already running publisher to ReInspect's read-only health display. ReInspect does not discover devices, open serial ports, start ROS, configure Jetson, capture images, start inference, or issue navigation commands. Receiving a report does not commission a robot or authorize physical dispatch.

## Address and authentication

Use the same configured local application origin as all three role applications. The current local origin is `http://127.0.0.1:8790`. Loopback refers to the computer running ReInspect: Codex 1 on another computer cannot reach this address until an operator explicitly supplies an authorized network transport or local tunnel. No external publication or tunnel is created by this implementation.

1. An operator provisions a dedicated active `integration` user with an active, unexpired membership for the intended property. This account is a service identity, not a manager/resident/worker account. No default integration credential is shipped.
2. `POST /api/v1/auth/login` with `{"email":"<provisioned identifier>","password":"<private credential>"}` returns an opaque session `token`. Existing sessions expire after twelve hours. Reauthenticate on 401; keep credentials and tokens outside the source package and application logs.
3. Send `Authorization: Bearer <token>` and `Content-Type: application/json` to `POST /api/v1/integrations/device-telemetry`.
4. A property manager reads `GET /api/v1/robots/{robot_id}/device-health`. Integration users cannot read this manager endpoint; resident and worker accounts cannot send or read fleet health.

The existing same-origin write protection applies when an `Origin` header is supplied. A service publisher normally omits this browser header. Do not invent an allowed origin or change the application's policy. HTTP is for the local origin only; any separately authorized network deployment requires a secured transport.

An operator can provision the service identity from the project root after migrations:

```sh
REINSPECT_WORKSPACE=production .venv/bin/python scripts/provision-integration.py \
  --property-id <existing-property-id> --username <new-service-username>
```

The command privately prompts twice for a 12–200 character password; no password argument, credential file or default password is used. It refuses to convert a resident, worker or manager account. Set `REINSPECT_RUNTIME` / `DATABASE_URL` only when using the same intentional override as the running server. Review the chosen property and environment first. The new identity has only the integration role and its one property membership. Rotate an existing active identity with the same command plus `--rotate-password`; rotation revokes its prior sessions and does not grant a different property membership. Provisioning and rotation append operator audit records. No provisioning command was run against existing application storage during this assignment.

## Versioned request

The machine-readable source of truth is [shared/contracts/device-health-telemetry.schema.json](shared/contracts/device-health-telemetry.schema.json), exported from `DeviceHealthTelemetry`. The endpoint is also included in the generated OpenAPI specification and shared contract ZIP. Existing `RobotTelemetry` and inspection event version 1 contracts remain compatible.

Required identifiers are `event_id`, `robot_id`, `device_id`, `property_id`; `heartbeat_at` is a timezone-aware RFC 3339 timestamp and `data_source` is `physical` or `recorded`. `schema_version` is `1.0` (default). Send a stable device identifier such as a deployment-assigned Jetson serial alias. The first authorized report binds this identifier to its registered robot. Subsequent attempts to attach the same identifier to another robot are refused. There is no public rebind endpoint; an audited operator migration is needed if equipment is replaced.

`robot_id` must already be registered in the same property. If a map is known, send both `map_id` and `map_revision`; they must exactly match the registered robot floor. If unavailable, send both as null. No map, floor, pose, capability or robot inventory record is created by ingestion.

| Field | Type / unit | Unknown value |
|---|---|---|
| `heartbeat_at` | Required timezone-aware timestamp when the publisher sampled this health report | Do not send a report without a trustworthy timestamp |
| `lidar_connected` | Boolean: measured driver connection | null |
| `lidar_scan_hz` | Nonnegative number, scans/s | null |
| `lidar_last_scan_at` | Timestamp of last actual scan | null |
| `camera_connected` | Boolean: measured camera connection | null |
| `camera_fps` | Nonnegative measured frames/s | null |
| `camera_last_frame_at` | Timestamp of last actual frame | null |
| `ai_service_health` | `healthy`, `degraded`, `unhealthy`, `starting`, `stopped` | null |
| `ai_inference_latency_ms` | Nonnegative measured latency, milliseconds | null |
| `ai_last_inference_at` | Timestamp of last completed actual inference | null |
| `arduino_connected` | Boolean: measured controller connection, never permission to control it | null |
| `jetson_cpu_percent` | Number in 0–100, normalized total utilization | null |
| `jetson_gpu_percent` | Number in 0–100 | null |
| `memory_percent` | Number in 0–100, used memory / total memory | null |
| `temperature_c` | Measured device temperature, °C; accepted range −100–200 | null |
| `battery_percent` | Number in 0–100 | null |
| `battery_voltage_v` | Nonnegative voltage, V | null |
| `battery_current_a` | Signed current, A; publisher must document its sign convention | null |
| `battery_charging` | Measured boolean | null |
| `battery_measured_at` | Timestamp of the actual battery sample | null |
| `localization_state` | `localized`, `localizing`, `lost`, `unavailable` | null |
| `localization_at` | Timestamp of the localization state observation | null |

Every measurement is optional and defaults to null. Null means unavailable or not measured; zero is a measured zero and false is a measured disconnection/noncharging condition. Do not substitute zeros, connected=true, nominal battery, default poses or an invented inference rate for unavailable data. Numeric fields reject booleans, strings and nonfinite values. Boolean fields reject strings and integers. Unrecognized keys are rejected. A disconnected camera/LiDAR cannot report a positive current frame/scan rate; an earlier last-frame/scan timestamp can remain as historical information.

Minimal unknown-measurement envelope (replace all identifiers and timestamp with registered, measured values before publishing):

```json
{
  "schema_version": "1.0",
  "event_id": "<unique-report-id>",
  "robot_id": "<registered-robot>",
  "device_id": "<stable-device-id>",
  "property_id": "<authorized-property>",
  "map_id": null,
  "map_revision": null,
  "heartbeat_at": "<actual-RFC3339-sample-time>",
  "data_source": "physical",
  "lidar_connected": null,
  "lidar_scan_hz": null,
  "lidar_last_scan_at": null,
  "camera_connected": null,
  "camera_fps": null,
  "ai_service_health": null,
  "ai_inference_latency_ms": null,
  "arduino_connected": null,
  "jetson_cpu_percent": null,
  "jetson_gpu_percent": null,
  "memory_percent": null,
  "temperature_c": null,
  "battery_percent": null,
  "localization_state": null,
  "localization_at": null
}
```

The placeholders deliberately are not a valid publishable event. Populate only measurements already available from the separately authorized Codex 1 service. `data_source` is publisher-declared provenance, not independent proof of hardware authenticity; recorded measurements remain labelled recorded.

## Freshness and response

New events return HTTP 201 with `id`, `created: true`, and `telemetry`. Repeating the same event identifier and equivalent normalized payload returns HTTP 201 with `created: false` and the original row identifier. Reusing the same identifier for altered content returns 409. UTC-offset-equivalent timestamp strings are canonicalized to UTC before comparison. Keep the original event identifier on a retry; generate a new identifier only for a new sample.

Reports are append-only. The authoritative current snapshot is the newest heartbeat for each device, not the latest arrival, so delayed packets cannot replace newer health. Maximum accepted sample age is 24 hours; these older reports remain stale on arrival. Future timestamps beyond 30 seconds of server clock tolerance are rejected. Child measurement timestamps cannot exceed their enclosing heartbeat by more than that same tolerance. Synchronize the publisher clock operationally; the server does not change device configuration.

`telemetry` preserves the nullable measured fields and adds:

- `id`, `received_at`, `evaluated_at`, and `heartbeat_age_seconds`.
- `connection`: `online` while the heartbeat is no more than 60 seconds old, otherwise `stale`.
- `connection_freshness`: separate `fresh`, `stale`, or `unknown` results for heartbeat, LiDAR scan, camera frame, AI inference, battery and localization.
- `component_status`: LiDAR, camera, controller, AI, navigation and battery status derived from the explicit measurements and timestamps.
- `freshness_thresholds_seconds` and `physical_execution_enabled: false`.

Stream and localization samples become stale after 15 seconds; heartbeat, battery and inference samples after 60 seconds. Missing timestamps remain unknown. A fresh heartbeat never makes an old scan, frame, inference or localization sample fresh. Driver connection and stream freshness are intentionally separate: `camera_connected: true` does not prove recent frames. Unknown battery timestamps do not produce an online battery status. Old measured values are retained with their stale labels rather than silently converted to zero. Freshness is reevaluated on every snapshot, without a state-changing timer or invented sensor event.

### Errors

| Status | Meaning / publisher response |
|---|---|
| 401 | Missing, inactive, expired or revoked service session; reauthenticate through the authorized provisioning process |
| 403 | Wrong account role; never retry with a resident/worker/manager credential |
| 404 | No active membership for the requested property |
| 409 | Device already bound elsewhere, event identifier conflict, or concurrent database conflict; inspect and do not overwrite |
| 422 | Invalid measurement, identifier/robot/property/map mismatch, or unacceptable timestamp; correct the publisher payload |

Use bounded exponential backoff for transport/server failures and preserve the original event on retries. A starting recommendation is one health report every five seconds, with measured rates computed by the publisher rather than assumed from that reporting interval. Retention and high-volume telemetry archival are deployment decisions; this endpoint is a low-frequency health interface, not a raw scan/image transport.

## Integration boundaries and verification

Migration `c126d1900007` adds `telemetry_devices` and `device_telemetry_readings`; existing robot records and telemetry contracts are untouched. The application must import `app.device_telemetry` before SQLAlchemy metadata operations and include its router. No credentials or automatic network/hardware clients are added by this feature.

Measured hardware availability is independent of commissioning, cargo limits, navigation safety, inspection evidence and motor permission. This endpoint cannot change robot pose, battery inventory fields, capabilities, missions, Arduino serial state or delivery status. Battery/utilization details are displayed from the passive health snapshot with freshness labels. Observation/inference evidence still uses the separate inspection event contract; health reports create no detections, repairs or verification outcomes.

The 30 cases in `tests/test_device_telemetry.py` exercise isolated synthetic payloads, all nullable fields, freshness, clock bounds, invalid values, device identity binding, out-of-order events, replay conflicts, role/property boundaries, operator provisioning/rotation and absence of mission/capability/pose side effects. The combined telemetry and existing version 1 contract suite passed 37 tests. An isolated Alembic upgrade from revision 0006 to 0007 preserved its sentinel property, created empty health tables and passed `foreign_key_check`; details are in `verification/telemetry-migration.json`. Actual Jetson/LiDAR/camera/controller measurements and network interoperability remain hardware dependent and were not exercised during this assignment. Final executed counts are recorded in the final audit test reports.
