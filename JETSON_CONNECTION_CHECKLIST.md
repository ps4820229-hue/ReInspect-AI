# Jetson connection checklist

Use this single checklist after Codex 1 completes its independent hardware service. The current laptop installation stays on loopback with physical operation disabled. All unchecked hardware items remain **unverified**, not connected by assumption. Use the approved backward-compatible v2 additions in `CODEX1_CONNECTION_REPLY.md` and `docs/JETSON_INTEGRATION_V2.md`; preserve existing v1/authentication interfaces.

## 1. Match identity, versions and scope

- [ ] Record the ReInspect source checkpoint and run `.venv/bin/python scripts/check-contract-freeze.py` on the laptop.
- [ ] Give Codex 1 the existing `JETSON_INTEGRATION_CONTRACT.md`, `JETSON_CAMERA_STREAM_CONTRACT.md`, `CAMERA_API_SPECIFICATION.md`, `shared/contracts/` schemas and camera handoff. Preserve their versioned field names and authentication interface.
- [ ] Confirm actual compute is NVIDIA Jetson Orin Nano 8GB. Record its real OS/JetPack/Python versions and supported media dependencies; laptop test versions are not Jetson compatibility evidence.
- [ ] Confirm the existing acquisition owner uses the FINGERS 1080 Hi-Res USB webcam. No Intel RealSense package or depth-camera assumption is needed.
- [ ] Register the genuine property and robot, using actual identifiers. Do not copy isolated QA records, fabricate a map or set commissioning/capability flags merely to pass validation.

## 2. Prepare private network and authentication

- [ ] Review [DEPLOYMENT.md](DEPLOYMENT.md). Keep backend host `127.0.0.1`, simulator off and both physical/live-control flags false.
- [ ] Have the network operator separately authorize a private route, exact private HTTPS interface, restricted source CIDR, hostname and trusted certificate. On this deployment, local TLS and the source-restricted forwarding identity are already active; verify them using the supplied public trust/configuration assets. Other deployments must separately prepare their own transport before activation. Do not expose a public router port or tunnel.
- [ ] Keep `FORWARDED_ALLOW_IPS=127.0.0.1`; retain same-origin and TLS verification. Confirm the certificate hostname/SAN, validity period and issuing CA from the Jetson.
- [ ] Provision a dedicated existing-role `integration` account with `scripts/provision-integration.py`, scoped to the genuine property. Store its private secret in Codex 1's protected service configuration; never commit it or use a dashboard password.
- [ ] Run `scripts/validate-connection.py` from the Jetson with the configured HTTPS origin, optional private CA, `--login --require-auth --property-id ACTUAL_PROPERTY_ID`. Verify backend flags, measured request round trip, integration role, property scope and successful temporary-session revocation. This sends no hardware data.
- [ ] Verify the existing API session lifetime and refresh/login handling with Codex 1; never substitute an unauthenticated camera URL or log the bearer token.

## 3. Verify telemetry truthfully

- [ ] Synchronize laptop/Jetson clocks and record synchronization quality. Use original capture timestamps, distinct received timestamps and monotonic sequence/event IDs according to existing contracts.
- [ ] Enable only Codex 1's authorized inbound read-only device-health publisher. Validate real property/robot/device bindings, event identity, units and freshness; confirm stale/future/replayed/mismatched data is rejected or marked unavailable as specified.
- [ ] Inspect administrator diagnostics for real Jetson, camera, AI, LiDAR, controller/Arduino, encoder, odometry, localization, mapping and navigation reports. Missing contract fields remain unavailable; a network ping or backend health response does not prove any of these services healthy.
- [ ] Verify last received telemetry, measured network/request latency and commissioning status separately. Never replace absent measurements with zero, a timer or a hard-coded connected state.
- [ ] For LiDAR/map/pose data, verify source, frame ID, map ID/revision, transform alignment and measured robot footprint before visualization. Use v2 raw laser and localization receivers as documented. Unverified sensor-frame scans never enter the map-aligned renderer or enable navigation.

## 4. Connect on-demand camera media

- [ ] Administrator binds the genuine integration account/device to the registered robot and configures the existing camera privacy policy/revisions. Explicitly grant only the intended administrators/property managers view and evidence permissions.
- [ ] Codex 1 supplies **one** acquisition pipeline shared by local AI and streaming, with privacy masking before any transmitted frame. Confirm authorized inspection and actual AI health independently of streaming state.
- [ ] Start at the existing 640×480 / 15-FPS target. Measure real delivery rate/resource usage before offering higher quality. Preserve navigation and inference priority; keep microphone/audio absent.
- [ ] Verify no media is transmitted after opening a dashboard alone. Only explicit **View live camera** creates demand. Confirm first-viewer start, additional viewers sharing acquisition, and last-viewer stop.
- [ ] Verify private browser-to-Jetson WebRTC routing. HTTPS protects signaling but does not provide a TURN relay; the frozen reference configures no default public STUN/TURN service.
- [ ] Verify real frame timestamps/identity, measured FPS, stale-frame removal, connection-loss handling and measurable latency. Test honest offline/unknown values before and after publisher failure.
- [ ] Verify stop, browser closure, logout, network interruption, session expiry, permission revocation and inactivity remove media demand within the documented lease bounds while local AI **continues**.
- [ ] Test authorized single-frame evidence using exact privacy-processed frame metadata. Verify denied resident/worker access, rejected revoked grants, unavailable/stale capture handling and audit history. Do not continuously record/upload video.

## 5. Acceptance and rollback

- [ ] Record actual Jetson resource use, image quality, timestamp synchronization and measured latency/FPS without claiming software fixtures as physical results.
- [ ] Leave motion, physical dispatch, navigation commands, Arduino writes and commissioning activation outside this software submission. A separate responsible engineer must perform safety acceptance before any physical operation.
- [ ] Preserve a matched laptop source/database/evidence/map backup and Codex 1 service configuration before enabling changes. Test shutdown and restoration using [DEPLOYMENT.md](DEPLOYMENT.md).
- [ ] Record remaining failures and real observations in an operator handover. Do not mark this checklist complete based on connectivity alone.

The laptop utilities never install/start a Jetson hardware service, access a USB camera, open serial ports, drive a robot or fabricate sensor data. The explicitly authorized SSH activator changes only its dedicated forwarding identity and Match policy; the application and TLS listener remain on loopback.
