# Live integration acceptance

20 December 2026 · ReInspect AMR-01 (`JETSON-AMR-01`) · BIT / Robotics Lab / Ground floor.

## Result and observation window

Receiving-side telemetry and raw LiDAR are **PASS**. Actual administrator and manager decoded/displayed camera playback was verified, but overall camera acceptance remains **BLOCKED BY PERMISSION** because the selected WebRTC transport used an unapproved global IPv6 route. Publisher privacy qualification also remained intermittent. Genuine AI observation/evidence reception is **WAITING FOR PUBLISHER**; no synthetic event was submitted.

Monitoring: **09:52:10–10:12:10 AM IST** (04:22:10–04:42:10 UTC). Last sample: `2026-12-20T04:42:11.356203+00:00`. Full window complete: **True**. New records received during this window: **236 health reports**, **3084 raw LiDAR packets**, **0 AI observations**. Passive evidence table contains **0 records**. Counts use new reception timestamps and unique record IDs, not pre-existing dashboard history. Database monitoring was read-only; browser checks used normal authenticated reads/viewing sessions.

## Capability acceptance

| Capability | Result | Verified evidence / limitation |
|---|---|---|
| Publisher authentication and identity binding | PASS | New physical-source records accepted under existing dedicated principal; robot/device/property match. No integration publisher 401 or schema 400/422 observed in captured request logs. |
| Jetson heartbeat, CPU/GPU/RAM/temperature | PASS | New timestamped reports and automatically updating dashboard values. |
| Camera acquisition and AI processing health | PASS | Fresh publisher measurements shown separately from browser stream rate; not model-accuracy verification. |
| Raw LiDAR reception and visualization | PASS | 1080 angular bins, invalid values represented by null and omitted from rendered points; changing sequence/range hashes and SVG points. |
| Mapping, localization and pose | WAITING FOR PUBLISHER | No calibrated map or verified pose supplied. Laser-frame visualization is explicitly unaligned. No coordinates invented. |
| Six requested dashboard routes | PASS | Correct route/heading, automatic polling and changed values without manual refresh, no JavaScript errors or horizontal overflow. |
| Responsive health/sensor presentation | PASS | 12 role/width/theme cases at390/768/1440 px, light/dark. Metadata-only screenshots visually inspected. |
| No automatic streaming on dashboard open | PASS | No browser peer or transmission demand created until explicit View live camera. |
| Administrator actual video playback | PASS | At04:36:21.525UTC visible640 × 480, readyState4,2 decoded frames; at 04:36:23.558UTC5 frames and progressing media time. |
| Manager actual video playback | PASS | At04:36:27.676UTC visible640 × 480 with3 decoded frames; at 04:36:29.592UTC5 frames and progressing media time. |
| Fullscreen enter and exit | PASS | Real browser fullscreen entered and exited through viewer controls. Stop also exits fullscreen. |
| Two simultaneous viewers and independent Stop | PASS | Latest short test reached2 viewers; remaining manager continued fresh displayed decoding after administrator stopped. Earlier attempt failed; stability beyond this short pass is not claimed. |
| Browser/backend last-viewer cleanup | PASS | All owned peers closed and demand returned0 / transmission_required=false at 04:36:32.157UTC. Inference/health continued. |
| Jetson actual last-peer transmitter cleanup | WAITING FOR PUBLISHER | Backend demand and browser teardown verified; Jetson process/socket cleanup requires Codex 1 confirmation. |
| Approved media route | BLOCKED BY PERMISSION | Actual selected transport was global IPv6 rather than the explicitly approved private IPv4 path. Test viewers closed; no further viewing initiated. Feedback transferred to Codex 1; no approval extended. |
| Stable privacy-qualified publisher | FAILED | Heartbeats alternate privacy_enforced true/false and backend correctly closes sessions when qualification is lost. Latest sampled qualification: False. This report does not certify redaction effectiveness. |
| Freshness and stale-frame hiding | PASS | Application correlates decoded RTP with publisher metadata; earlier connection retained ICE but hid image when fresh correlation stopped. No stale image accepted as Live. |
| Sustained640 × 480 at15 FPS target | FAILED | Actual latest browser RTP measured2 FPS and displayed latency1044–1959 ms; acquisition~30 FPS is a separate measurement. |
| AI overlays/alignment | BLOCKED BY PERMISSION | Policy disables overlays; disabled control verified. No detection/alignment claim. |
| Evidence capture | BLOCKED BY PERMISSION | One-hour grant exists, but no image was captured under this monitoring task's explicit prohibition on private imagery capture. End-to-end capture not verified here. |
| Genuine AI observations/evidence reception | WAITING FOR PUBLISHER | Zero genuine new observations/evidence; no finding/model-failure inference from absence. Manager inspection screen inspected in empty state. |
| Resident/worker access | PASS | Existing backend role restrictions preserved; focused camera safety tests passed. No new grant. |
| Grant expiry configuration (10:33:55 AM IST) | PASS | Existing bounded server-side expiry retained unchanged; this window ended before expiry so actual expiry-boundary timing is not newly observed. |
| Microphone / continuous recording | PASS | Audio disabled in all demand responses and browser tests; no video/image evidence recorded. |
| Physical operation protections | PASS | Physical dispatch/live adapter disabled; no motor, navigation, Arduino or hardware-service commands executed. |

## Measured performance

Minimum / median / maximum across genuine new health reports; units as shown. These are publisher measurements and not independent sensor calibration or benchmark results.

| Measurement | Min / median / max |
|---|---|
| CPU utilisation (%) | 15.2 / 26.8 / 68.7 |
| GPU utilisation (%) | 0.0 / 47.5 / 99.0 |
| RAM utilisation (%) | 25.5 / 38.4 / 40.7 |
| Temperature (°C) | 54.5 / 56.7 / 60.5 |
| Camera acquisition (FPS) | 29.8 / 30.0 / 32.7 |
| Complete AI inspection (FPS) | 2.4 / 3.1 / 5.3 |
| AI inference latency (ms) | 139.5 / 318.6 / 486.3 |
| Hardware LiDAR scan frequency (Hz) | 12.9 / 13.1 / 13.3 |
| Per-packet LiDAR reception frequency (Hz) | 0.2 / 2.7 / 3.1 |
| Publisher heartbeat timestamp to reception (ms) | 12.0 / 27.3 / 1151.5 |

Timestamp differences depend on publisher clock synchronization and are not independently calibrated one-way network latency. LiDAR payloads report synchronization uncertainty; UI displays it. Driver scan frequency differs from downsampled HTTP reception. Detailed counts/statistics: [measured results](verification/live-integration/measured-results.json).

## Browser coverage and application changes

All requested pages were opened in real Chromium: `/admin/control`, `/admin/maps`, `/admin/robots`, `/manager/`, `/manager/robots`, `/manager/inspections`. Existing authenticated polling updates health and raw scans; no new socket dependency or API contract was introduced. The six-page run observed31/23/23/1/19/3 relevant automatic requests respectively. LiDAR pages rendered changing real points, not a fabricated occupancy map.

Administrator control, mapping and equipment pages now reuse a shared measured-health panel and raw-sensor viewer. Obsolete no-LiDAR placeholders were replaced. Nullable controller/pose states remain unverified. Raw scan viewing radius fits received valid ranges while retaining the physical sensor maximum separately. Numeric values are readable; stale/access-denied states remain explicit. Shared camera overlay controls respect policy; fullscreen now provides a working explicit exit. Static assets were staged and promoted atomically, retaining existing chunks. Backend, SSH/TLS, credentials, bindings and permissions were not restarted or changed.

TypeScript checks, both frontend builds,16 focused JavaScript safety tests,12 responsive cases and6 actual-route browser checks passed. Existing contract verification passed63 contract files and5 authentication definitions unchanged. A historical broader isolated regression run passed596 backend tests; it is not a new full hardware test.

## HTTP errors and investigation

The read-only monitor captured request status/path metadata without credentials or payload content. Capture began after the initial monitor setup; record reception counts cover the full20 minute window. One 401was the browser check's own logout/teardown GET to the raw-sensor endpoint, not a publisher authentication failure. Four favicon 404s were cosmetic; administrator favicon was corrected. Camera 409s included10 publisher-heartbeat conflicts around lease handover,5 viewer-session requests rejected while the publisher was unqualified, and2 frame uploads targeting already-closed sessions. The log does not contain rejected response bodies, so no more precise payload diagnosis is claimed. No observed400/422 schema mismatch justified a backend/API change.

```json
[
  {
    "status": 401,
    "method": "GET",
    "path": "/api/v2/robots/JETSON-AMR-01/sensors/lidar",
    "count": 1
  },
  {
    "status": 404,
    "method": "GET",
    "path": "/favicon.ico/",
    "count": 4
  },
  {
    "status": 409,
    "method": "POST",
    "path": "/api/v1/camera/publisher/robots/JETSON-AMR-01/heartbeat",
    "count": 10
  },
  {
    "status": 409,
    "method": "POST",
    "path": "/api/v1/camera/robots/JETSON-AMR-01/sessions",
    "count": 5
  },
  {
    "status": 409,
    "method": "POST",
    "path": "/api/v2/camera/publisher/sessions/CAM-2bf056734e884fb2/frames",
    "count": 1
  },
  {
    "status": 409,
    "method": "POST",
    "path": "/api/v2/camera/publisher/sessions/CAM-dc93bc5b90304763/frames",
    "count": 1
  }
]
```

## Evidence and coordination

No private camera pixels/video/evidence were saved. Live-camera stages and evidence images were masked in dashboard screenshots. Screenshots show real health and raw sensor values, with no tokens or personal accounts:

- [Jetson measurements](screenshots/live-integration/jetson-hardware-measurements.png)
- [Raw LiDAR](screenshots/live-integration/raw-lidar-visualization.png)
- [Administrator control](screenshots/live-integration/admin-control-live-metadata.png)
- [Administrator mapping](screenshots/live-integration/admin-maps-live-metadata.png)
- [Administrator equipment](screenshots/live-integration/admin-robots-live-metadata.png)
- [Manager overview](screenshots/live-integration/manager-overview-live-metadata.png)
- [Manager equipment](screenshots/live-integration/manager-robots-live-metadata.png)
- [Manager inspections](screenshots/live-integration/manager-inspections-live-metadata.png)

`CODEX1_INTEGRATION_FEEDBACK.md` was transferred through the existing separately authenticated bit SFTP connection with pinned strict host-key verification and remote SHA-256 comparison. It identifies actual timestamps, qualification changes, prior/updated playback outcomes and the selected unapproved route. Remote path: `[operator-local-path]`. No credentials/private keys are in that document. No further camera attempts were made after identifying the selected route issue.

Codex 1 should next correct approved-private-address ICE routing, maintain truthful fail-closed privacy qualification, confirm actual last-viewer transmitter cleanup, and publish only genuine approved-area AI observations when produced. Do not fabricate findings or extend permissions.

## Desktop secondary deliverable

`../ReInspect-Desktop-Release.zip` contains the Linux Debian package, double-click/menu launcher, application icon, lightweight splash/control center, owned background backend, connection monitoring, single-instance guard, clean shutdown and browser fallback. Eight lifecycle/security tests, five browser checks and an independent clean Debian-payload extraction/dependency installation/start/restart/data-preservation test passed. It uses a browser app window, not an embedded native webview. First launch requires network access for pinned Python dependencies. Linux x86-64 was tested; ARM64 hardware installation is not claimed. Build and test storage is isolated from the active integration. Existing project data/accounts and network configuration remain untouched.
