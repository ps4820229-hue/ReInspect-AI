# Codex 1 — on-demand raw LiDAR publisher, contract 2.1

20 December 2026. This changes raw scan transmission only. Preserve the existing authenticated SSH/TLS connection, certificate validation, integration identity, telemetry, camera service, AI pipeline and hardware services. No new credential is required or supplied.

## Deployment readiness

**READY:** application endpoints deployed and health/TLS verified at `2026-12-20T05:00:39.886683+00:00` (10:30:39 AM IST). Full backend regression passed 618 tests, JavaScript 66, focused browser 30 and isolated actual-HTTP/software-publisher checks 6. One necessary application-backend restart took 7.24 seconds; the existing SSH tunnel, TLS proxy, credentials, property/account records and hardware services were preserved. New administrator/manager assets were promoted atomically. No operational manager LiDAR grant was automatically created. Codex 1 may now register the existing device for 2.1, poll demand and follow the publishing lease; the default is no viewer and no raw publishing. The machine-readable companion is `LIDAR_VIEWING_CONTRACT.json`; focused receiving-side/browser results are in `LIDAR_UI_TEST_RESULTS.md`.

## Assigned identity and unchanged boundaries

- Property: `property-workspace` — Bannari Amman Institute of Technology (BIT).
- Robot: `JETSON-AMR-01` — ReInspect AMR-01.
- Device: `jetson-orin-nano-amr-01`.
- Physical context: Robotics Lab → Ground floor; no calibrated map/pose is asserted.
- Use the existing integration account and its active `lidar_scan` binding, existing base URL and trust configuration. Do not regenerate credentials, recreate the tunnel or disable verification.

Local LiDAR acquisition may continue for authorised local processing. Only downsampled raw HTTP scan publishing becomes demand driven. Lightweight `device_telemetry` must continue whether or not anyone views raw ranges. Do not access Arduino, move motors, enable navigation, alter firmware or change AI models.

## Publisher sequence

1. On publisher startup or an explicit binding revision change, send `POST /api/v2/integrations/lidar-viewing/register` with the existing authenticated identity:

   ```json
   {"schema_version":"2.1","property_id":"property-workspace","robot_id":"JETSON-AMR-01","device_id":"jetson-orin-nano-amr-01"}
   ```

   Registration is opt-in; it does not create a viewer or start raw transmission. Do not re-register on every demand poll. It deliberately resets the publisher's current demand lease.

2. Poll `GET /api/v2/integrations/lidar-demand?property_id=property-workspace&robot_id=JETSON-AMR-01&device_id=jetson-orin-nano-amr-01` at the returned interval (currently one second). These small authenticated requests contain no raw scan arrays.
3. With no eligible viewers, expect `demanded:false`, `demand_id:null`, `viewer_count:0` and `max_transmission_seconds:0`. Send **zero raw scan POSTs** in this state. Keep local sensing and health telemetry running.
4. After an explicit authorised viewer starts, expect `demanded:true`, an opaque `demand_id`, viewer count, server `expires_at` and at most five seconds of `max_transmission_seconds`. Publish the latest genuine scan to `POST /api/v2/integrations/lidar-scans/on-demand` at a maximum target preview rate of three scans per second. Use schema version `2.1` and add that exact `demand_id`; all genuine raw-scan identity, time, frame, units, angular fields, sequence and null-invalid-range semantics remain unchanged.
5. Use a monotonic watchdog independent of retry loops. Set its deadline from the **start of the successful demand request**, plus `min(max_transmission_seconds, 5)`, never from receipt of a delayed response. Discard a response whose server expiry has already passed; conservative early stopping is preferable when clock uncertainty prevents proving validity. Never let a slow response or retry extend the old lease.
6. Stop raw POSTs immediately on `demanded:false`, changed/expired demand, lease deadline, permission/authentication rejection or inability to maintain a valid demand lease. A transient network outage may retry the small demand request; it must not keep raw transmission alive beyond the last confirmed lease.
7. Multiple browsers share one publisher demand and the existing local scan source. Removing one viewer must not stop publishing while another eligible viewer remains. Removing the last viewer must stop raw publishing within the polling/watchdog bound. Do not open a physical sensor per browser or stop its local acquisition when a viewer leaves.

The server additionally rejects raw POSTs without current authorised demand; this receiving-side rejection does **not** prove the Jetson stopped sending network bytes. Please measure outgoing raw HTTP requests locally for zero-viewer, first-viewer, two-viewer, last-viewer and network-loss cases and return non-secret counts/timestamps.

## Payload and compatibility

The companion JSON embeds the actual Pydantic input schema for `OnDemandRawLidarScan`. A new request is the established v2 raw scan with `schema_version:"2.1"` and `demand_id` added. The backend reuses the existing validated bounded ingestion path and stores the established normalized 2.0 sensor body; its new response envelope identifies version 2.1. No coordinates are synthesized, calibrated or interpolated.

The existing `POST /api/v2/integrations/lidar-scans` URL and 2.0 payload schema remain present, with an intentional new authorization precondition: **409 when no authorised viewer demands raw scans**. Before opt-in, a legacy publisher may be accepted only during active viewer demand and remains labelled `legacy_unverified`. After registering for 2.1, use the new endpoint and current demand ID; the legacy endpoint is not a bypass. Do not retry raw POSTs continuously on 409.

Existing `GET /api/v2/robots/{robot_id}/sensors/lidar` preserves its body schema but requires the owned active viewing session in `X-ReInspect-Lidar-Session`. The dashboard normally uses the new session-scoped `/scan` read. Scans received before a new viewer's session began are not shown as a new live preview. Localization reports, camera operations, AI evidence routes, health publishing and authentication remain separate and unchanged.

## Browser session behavior

- Dashboard opening requests lightweight health only. No implicit viewer, raw fetch or automatic restart.
- Scoped administrators can explicitly start. Managers additionally need an explicit unexpired robot-scoped LiDAR grant; none is created automatically in the operational database. Residents/workers are denied by the backend.
- Viewer lease: at most 30 seconds, renewed after 10 seconds, at most 600 seconds total, further bounded by applicable authentication, membership and grant expiry.
- Stop, page navigation, hidden tab, logout and connection loss stop the owned preview. Browser close events are only an early cleanup opportunity; server-side expiry and demand recomputation remain authoritative.
- Expired sessions cannot renew or automatically reopen. A fresh explicit click is required.
- Default plot radius is fixed at 5 m. Manual zoom/presets 2/5/10/16 m do not change in response to incoming scan ranges. Equal axes and a stationary sensor origin preserve real polar coordinates.

## Expected errors

| Status | Required publisher response |
| --- | --- |
| 401 | Stop raw publishing; existing authentication is absent/expired. Do not create credentials automatically. |
| 403 / scoped 404 | Stop raw publishing; capability/property authority is unavailable. Do not bypass restrictions. |
| 409 | Stop raw publishing and inspect demand/registration/session state. Never fall back to an ungated route. |
| 422 | Correct the actual schema/identity/clock/range validation problem; never replace invalid physical measurements with invented values. |
| Network timeout | Fail closed at the monotonic demand deadline; continue local sensing and independent lightweight health as allowed. |

## Acceptance still owned by Codex 1

The application cannot certify network silence from a server-side 409 or a hidden chart. Confirm actual raw POST counts are zero with no viewers, after last viewer, after demand loss and after permission expiry. Confirm local LiDAR processing and health continue. Report driver scan frequency, preview publishing frequency and capture-clock uncertainty separately. Return observed results without tokens, passwords, private keys or private imagery.

Existing live-camera authorization expires at 10:33:55 AM IST on 20 December 2026 and is not extended by LiDAR viewing. The independent approved-private-IPv4 camera routing issue remains open. Do not treat this handoff as permission to change camera grants or media peers.

## Post-deployment browser result

All six requested active dashboard routes loaded without implicit raw scan requests or viewing leases. An explicit administrator request created a bounded lease and the viewer waited 15 seconds for a new scan, then Stop closed the owned preview. No new Jetson packet arrived during that attempt; this is WAITING FOR PUBLISHER, not an application-side proof of zero network transmission. Please now adapt/register the genuine publisher and test the first/last-viewer demand sequence. The isolated actual-HTTP software publisher already passed that full path. No operational manager LiDAR grant was added; managers remain denied until an explicitly authorised administrator grants the relevant permission.

The original camera/AI testing authorisation ends at 10:33:55 AM IST today. Do not extend it or treat this LiDAR handoff as a new camera/AI approval. Existing camera route/privacy issues remain separate.
