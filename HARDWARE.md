# Hardware and commissioning boundary

The target edge computer is **NVIDIA Jetson Orin Nano 8GB**. The specified imaging device is a **FINGERS 1080 Hi-Res USB webcam**. No Intel RealSense dependency is required or introduced. This specification is not proof that a device is connected, commissioned or performing to a measured standard.

| Component | Intended responsibility | Status in this repository |
| --- | --- | --- |
| Laptop/backend host | Four browser applications, API, database, evidence and workflow coordination | Implemented software; local startup and tests are documented separately |
| Jetson Orin Nano 8GB | Existing local AI pipeline and separately integrated camera publisher | Contract/reference adapter prepared; physical service owned by Codex 1 |
| USB webcam | One acquisition source shared with local inference and a privacy-processed viewing branch | No device is opened by the backend or dashboard |
| LiDAR | Scans for separately integrated mapping/localization | Read-only contracts and defensive display; no live scan is assumed |
| Arduino / encoders | Existing low-level robot interface and feedback | External commissioning required; no serial commands in this delivery |
| Odometry / localization | Timed, frame-aligned measurements | Null or unavailable unless backed by valid telemetry |
| Navigation / material carrier | Commissioned robot operation and verified cargo capability | Physical operation disabled; software planning does not prove hardware readiness |

## Camera operating limits

Video transmission is off by default. A grant, current policy, authenticated session and explicit viewing action are required. The target viewing profile is 640×480 at up to 15 FPS; those values are limits, not measured performance. The publisher must retain a single acquisition owner, keep inference independent of viewing, transmit video without audio, enforce privacy before transmission and stop the media branch when demand expires. See [the frozen camera publisher contract](JETSON_CAMERA_STREAM_CONTRACT.md).

## Before a hardware connection

Use [the connection checklist](JETSON_CONNECTION_CHECKLIST.md), [deployment instructions](DEPLOYMENT.md) and existing provisioning tools. Verify dedicated account/property/device scope, reviewed HTTPS origin, time synchronization, network reachability and truthful service health. Test network interruption and logout before operational viewing. Confirm that movement remains disabled during read-only integration work.

No measured camera FPS, model accuracy, localization error, robot speed, payload capacity or battery runtime is claimed here. No physical commissioning was performed as part of submission preparation.
