# Administrator diagnostics API addendum

This additive presentation endpoint supports **Administrator → Diagnostics** at
`/admin/diagnostics`. It does not alter the existing publisher, telemetry,
authentication, mapping or manager device-health contracts. Frozen shared
contract exports remain unchanged.

## Read registered robot diagnostics

`GET /api/v1/admin/robots/{robot_id}/diagnostics`

Requires the existing authenticated administrator session and an active
property scope for the registered robot. The endpoint opens no device,
connection, camera stream or control session. It writes no operational records.
Manager, resident, worker and integration accounts receive `403`; an absent
session receives `401`; inaccessible or missing robots receive `404`.

Response:

| Field | Meaning |
| --- | --- |
| `robot_id`, `property_id` | Authorized registered equipment scope |
| `evaluated_at` | Backend evaluation time |
| `devices` | Existing `robot_device_health` projection: latest authenticated report per device, original source and timestamps, independently evaluated heartbeat and sensor freshness |
| `encoder_feedback_available` | `null`; no ingested measurement establishes encoder feedback |
| `jetson_network_latency_ms` | `null`; no Jetson round-trip measurement is available |
| `hardware_commissioning_status` | `unverified`; a telemetry heartbeat does not commission hardware |
| `physical_execution_enabled` | `false` |

An empty `devices` list means no authenticated device-health report was received.
Missing measurements remain null; stale samples retain their timestamps and are
not upgraded to connected hardware. Recorded reports remain labeled recorded in
the UI. The existing manager-only
`GET /api/v1/robots/{robot_id}/device-health` authorization stays unchanged.

The page also reads existing administrator workspace, mapping status, control
inventory and camera publisher status. A camera heartbeat does not establish
AI, LiDAR, controller or navigation health. Mapping information is displayed only
when its exact property and robot match the selection. Browser-to-backend
request latency is explicitly distinguished from unavailable Jetson latency.
Opening or refreshing the page never requests a video session.

## Verification

`python -m pytest -q tests/test_admin_diagnostics.py`

Isolated tests cover empty inventory, unchanged robot state, absence of invented
measurements, role restrictions, cross-property denial, preserved manager
endpoint authorization, and timestamped stale recorded telemetry without
commissioning or physical execution.
