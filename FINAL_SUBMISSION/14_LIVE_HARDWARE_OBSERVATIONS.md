# Live receiving-side observations — 20 December 2026

A 20 minute application-side observation window received 236 new authenticated health reports and 3084 raw LiDAR packets for the registered physical AMR. This is receiving-side integration evidence, not a field trial or safety certification. The operating area was the authorised stationary Robotics Lab testing area. Physical movement remained disabled.

Median publisher measurements: CPU 26.8%, GPU 47.5%, RAM 38.4%, temperature 56.7°C, camera acquisition 30.0FPS, complete AI inspection 3.1FPS, hardware LiDAR scanning 13.1Hz. Median per-packet LiDAR reception rate was 2.7Hz. Local acquisition and network/browser playback are separate measurements.

Real administrator and manager browser playback briefly passed at 640×480, approximately 2FPS and 1044–1959ms displayed latency. Fullscreen, two viewers, independent stop and final backend-demand cleanup passed in the latest short test. Camera acceptance remains blocked: the actual selected transport used an unapproved IPv6 route, and publisher privacy qualification was intermittent. No private image or video was saved. No further viewing was initiated after discovering the route issue.

There were 0 genuine new AI observations and 0 passive evidence records. Absence of an event is not evidence of model failure or a successful issue detection. No model-accuracy, map calibration, localization, navigation, payload, battery-runtime or field-impact result is claimed.

## Metadata-only evidence

![Measured Jetson health](screenshots/live-jetson-health.png)

![Received raw laser-frame returns](screenshots/live-raw-lidar.png)

These screenshots show received values and raw laser-frame ranges. The scan is not aligned to a calibrated map. Invalid/null returns are omitted from the point display. Current sensor values change over time.

The complete repository includes LIVE_INTEGRATION_ACCEPTANCE.md and verification/live-integration/measured-results.json with the window, distributions, error counts and capability classifications. Hardware-side corrections belong to Codex 1; the existing SSH/TLS connection, permissions and hardware services were preserved.
