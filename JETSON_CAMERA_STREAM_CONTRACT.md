# Jetson camera publisher contract — version 1

## Integration ownership

Target device: NVIDIA Jetson Orin Nano 8 GB; source: FINGERS 1080 Hi-Res USB webcam. Reuse Codex 1's **existing single acquisition and AI inference pipeline**. Do not add another capture owner, another AI model, a RealSense dependency, a microphone track, camera reopening per viewer or any robot motion/control behavior.

The provided reference is a **library**, not a service installer. Importing it opens no devices, starts no listeners, changes no Jetson services and accesses no network. Codex 1 supplies existing frame callbacks, genuine health metadata, credentials and a reviewed deployment origin. This work does not authorize connecting to physical hardware.

## Provisioning sequence

1. Register the robot/property through the existing administrator inventory flow.
2. Provision a dedicated `integration` account using the existing provisioning tooling; give it active membership only in the relevant property. Obtain an opaque login bearer with `POST /api/v1/auth/login`. Never embed credentials in URLs, source, archives or SDP.
3. An administrator sets `/api/v1/camera/robots/{robot_id}/policy`: explicit `enabled`, evidence/overlay booleans, the current `privacy_revision`, the integration account's user ID and stable `device_id`, using optimistic `revision` (zero for the first write).
4. Administrators explicitly grant a particular administrator/property manager viewing access with an expiry of at most eight hours. Evidence capture requires a separate permission.
5. Run heartbeat/demand polling even while there are **zero media viewers**. A camera heartbeat is metadata; it must not cause video transmission.

Use HTTPS for remote signaling. The standalone client accepts HTTP only for loopback software tests, rejects credential-bearing origins and redirects, sends `Authorization: Bearer …` headers, bounds response sizes and uses four-second request timeouts. Do not log bearer values, SDP, ICE credentials or images.

## Publisher heartbeat

`POST /api/v1/camera/publisher/robots/{robot_id}/heartbeat`

```json
{
  "device_id": "registered-usb-camera-device",
  "publisher_instance_id": "fresh-process-instance-id",
  "policy_revision": 1,
  "privacy_revision": "approved-property-privacy-revision",
  "camera_connected": false,
  "privacy_enforced": false,
  "authorized_inspection": false,
  "frame": null
}
```

The values above intentionally report offline, not readiness. Set flags true only from the existing service's verified current state. `authorized_inspection` means local inspection authorization is currently valid; it is not a request to start inference. Stop or block the media branch if authorization or privacy enforcement becomes invalid. Local inference follows its own authorization lifecycle.

When available `frame` contains `frame_id`, timezone-aware `captured_at`, actual `width`/`height` (bounded at 640×480), nullable measured `fps` (≤15), nullable `latency_ms`, `clock_synchronized`, nullable video `rtp_timestamp` and optional normalized detections. Clock synchronization cannot be assumed. A detections rectangle is normalized x/y/width/height within [0,1], fully within the frame. Its image coordinates refer to the privacy-processed transmitted frame. A stream may encode different RTP timestamp bases for different peers. After negotiation, publish peer-specific current `CameraFrame` metadata with `POST /api/v1/camera/publisher/sessions/{session_id}/frame` only when the **actual outgoing encoded RTP timestamp** is proven. Assigning PyAV input `pts` alone does not prove the final sender RTP timestamp (the sender can add an offset). Send no overlay association unless that peer's mapping is proven. Global heartbeat frame metadata is displayed with `rtp_timestamp:null` and empty detections as a safe fallback. Metadata-only inference detections must never be presented as matching the visible frame.

The server requires fresh frame capture (three seconds), rejects future/stale evidence, and uses its own receipt clock for publisher freshness. Never substitute server receipt time for actual capture time. A heartbeat with `frame:null` truthfully reports no usable frame.

## Demand and WebRTC signaling

Poll `GET /api/v1/camera/publisher/robots/{robot_id}/demand` every **two seconds**. The response contains:

- `transmission_required`, `viewer_count` and `lease_seconds` (15 maximum).
- Current `policy_revision` and `privacy_revision`.
- `privacy_scope`: `floor_id`, immutable `map_revision`, restricted-zone IDs/kinds/polygons and `configuration_digest`. Confirm this exact scope with the existing privacy implementation before attesting enforcement. A changed map revision or zone geometry invalidates viewing until an administrator reconfirms policy.
- Default `target` profile, 640×480 at 15 FPS.
- `sessions`, each with `id`, nullable `offer_sdp` and bounded `evidence_requests`.

Validate current policy/authorization before attaching any source to a peer. Receive the browser's **one-video-section receive-only offer**, create a send-only video answer and return `POST /api/v1/camera/publisher/sessions/{session_id}/answer` with `{"sdp":"<complete answer>"}`. ICE gathering completes before signaling; there is no trickle candidate endpoint in version 1. Reject audio, extra media and data channels. The optional `aiortc_peer.py` provides this answer factory without default public ICE servers.

Create media peers only for current demanded sessions. Drop peers absent from the latest response. On the last viewer leaving, close all media tracks/peers; do not stop inference, release USB capture or alter navigation. Enforce a local monotonic **15-second demand lease** independently of HTTP polling. Failed or expired authentication, policy mismatch, privacy failure or network error must close transmission immediately or at the bounded watchdog deadline; a delayed response must never extend an old lease retroactively.

`publisher_instance_id` fences a particular running publisher. Only the configured integration identity/device may report for the robot. A fresh publisher process must use a new identifier. Do not run multiple camera owners or multiple competing publishers for one robot.

## Shared acquisition adapter

`shared_pipeline.py` provides `SharedFrameHub` and `RedactedFrame`. The **existing acquisition owner** publishes after privacy processing:

```python
# Existing AI pipeline remains the sole acquisition owner.
# These names are application-provided, not supplied device-opening functions.
hub.set_policy(current_privacy_revision)
hub.publish_redacted(RedactedFrame(
    image=privacy_processed_av_frame,
    captured_at_ms=actual_capture_utc_ms,
    sequence=monotonic_frame_sequence,
    policy_revision=current_privacy_revision,
    privacy_applied=True,
))
```

The hub retains no frame for future subscribers, bounds every viewer queue to one latest frame, rejects replayed/stale/future or unredacted frames, and flushes queued images on policy changes. Calls run on the owning asyncio loop; use `loop.call_soon_threadsafe` from acquisition threads. Keep original inference frames independent of encoder transformations. Never put raw sensitive frames into the viewer hub. Optional `webrtc_track.py` limits output to 15 FPS and converts only the viewer branch to 640×480.

## Evidence adapter

Every request includes an opaque request ID. Handle once and reply to `POST /api/v1/camera/publisher/sessions/{session_id}/evidence-receipt` with:

```json
{
  "evidence_request_id": "request-id-from-demand",
  "status": "failed",
  "failure_reason": "Secure local evidence capture adapter is not configured"
}
```

A successful receipt requires `status:"captured"`, actual `captured_at`, exact `frame_id` and lower-case SHA-256 `sha256` for a single privacy-processed captured image. The receipt endpoint stores metadata, **not image bytes**. For application-managed evidence storage, the publisher uploads the exact requested privacy-processed image using multipart `POST /api/v1/camera/publisher/sessions/{session_id}/evidence/{evidence_request_id}/image`, fields `file`, `frame_id`, `captured_at`. JPEG/PNG is limited to 2 MiB and 640×480. The server rechecks active viewing/evidence authority and the 30-second request deadline, decodes to RGB and re-encodes a private JPEG without EXIF. The viewer retrieves metadata at `GET /api/v1/camera/evidence/{id}` and authenticated bytes at `/image`; no public URL or token-in-URL is issued. The reference `CameraAPI.upload_evidence()` implements this bounded one-shot upload.

An evidence handler must use an existing bounded exact-frame cache; if the requested frame is unavailable, return failed instead of capturing a different image. If the handler uploads successfully, it returns `None` to the publisher orchestrator because the upload acknowledges the request; otherwise return a failure receipt. No automatic recording, continuous image upload or fake success is permitted. The reference defaults to the explicit failure above.

## Software checks and on-device acceptance

From this source directory run:

```bash
PYTHONPATH=integrations/camera-publisher python3 -m unittest discover -s integrations/camera-publisher/tests -v
```

From a standalone extracted camera handoff, use the same paths if its root includes `integrations/`; otherwise the package README gives its exact root command. Optional media dependencies are isolated in `requirements-webrtc.txt`. They add no USB or inference drivers. The dependency-free suite comprises thirteen tests; the optional two-viewer media test adds one. Actual results are recorded in `CAMERA_ACCESS_TEST_RESULTS.md` by the application integrator.

Before physical deployment, Codex 1 must verify: one USB open across viewers; inference unaffected by zero/last viewer; no audio devices/tracks; first/last viewer transitions; logout/revocation/inactivity/watchdog cleanup; privacy zones with unavailable localization; exact frame/detection association; real capture timestamps; measured 640×480/15-FPS budget under inference/navigation load; codec availability; authenticated HTTPS/TURN reachability; and bounded peer/encoder cleanup after cable/network loss. None is inferred from a software test.
