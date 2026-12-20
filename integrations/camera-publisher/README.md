# ReInspect Jetson publisher integration reference

These camera-independent library modules attach an existing privacy-processed acquisition pipeline to ReInspect's authenticated, explicitly requested video sessions. They do not open USB devices, run AI models, start a service, enable audio or operate the robot.

- `shared_pipeline.py`: dependency-free latest-frame hub; one source, multiple bounded consumers, privacy revision and freshness checks.
- `publisher.py`: authenticated API client and lease/watchdog-driven demand reconciliation. Inject truthful heartbeat metadata, a peer factory and an optional secure single-image evidence adapter. `CameraAPI.upload_evidence()` sends only an explicit requested privacy-processed JPEG/PNG and exact frame metadata; it never acquires a frame.
- `webrtc_track.py`, `aiortc_peer.py`: optional 640×480 / 15-FPS video-only media adapter. No default STUN/TURN server; no camera capture API.
- `tests/`: isolated contract tests; optional software peer interoperability test if included by the integrator.

From the full source or handoff root:

```bash
PYTHONPATH=integrations/camera-publisher python3 -m unittest discover -s integrations/camera-publisher/tests -v
```

The dependency-free tests need only Python 3.10+. An optional test importing aiortc/PyAV may skip until installed. For optional media interoperability, create a separate environment and install `integrations/camera-publisher/requirements-webrtc.txt`. On Jetson, first check Python, wheel/codec and hardware resource compatibility; this reference does not install system codecs/drivers or select hardware encoding.

The application integrator verified optional dependencies **aiortc 1.14.0 / PyAV 16.1.0 / pyOpenSSL 25.3.0** on the isolated development host. This is not a Jetson compatibility claim. Match supported platform versions and rerun tests before deployment. The [aiortc 1.14 changelog](https://aiortc.readthedocs.io/en/latest/changelog.html) calls for pyOpenSSL 25.x; the reference pins the validated library combination rather than changing TLS/DTLS security settings.

Integration structure, to be called from the existing async AI service:

```python
from shared_pipeline import SharedFrameHub
from publisher import CameraAPI, CameraPublisher
from aiortc_peer import peer_factory

hub = SharedFrameHub()
# Secrets come from the existing secure configuration; no defaults are shipped.
api = CameraAPI(configured_https_origin, provisioned_integration_bearer)
publisher = CameraPublisher(api, registered_robot_id, hub,
    heartbeat_provider=existing_service_current_camera_metadata,
    peer_factory=peer_factory(hub),
    evidence_handler=existing_secure_single_image_evidence_adapter)
# Existing acquisition owner calls hub.publish_redacted(...).
# await publisher.run() runs alongside, independently from local inference.
```

The example names are injection points, not a runnable physical service. Import and dependency-free tests are independently runnable. Nothing will claim online until Codex 1 supplies real metadata and the administrator configures the policy/grants. Calling `publisher.stop()` closes media only. Never use it to release the camera or stop inference.

See the handoff's `JETSON_CAMERA_STREAM_CONTRACT.md`, `CAMERA_API_SPECIFICATION.md` and `LIVE_CAMERA_ARCHITECTURE.md` for all field definitions, privacy/evidence obligations, freshness rules and physical acceptance requirements. API bearer tokens never belong in source, console output, signaling SDP or a stream URL.

An evidence handler may call `await api.upload_evidence(session_id, request["id"], image_bytes=..., frame_id=request["frame_id"], captured_at=request["captured_at"])` using the exact requested privacy-processed image from its bounded cache, then return `None` because upload acknowledges the request. If absent/stale, return a failed receipt; never substitute the next camera frame.
