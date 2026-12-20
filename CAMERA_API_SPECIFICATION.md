# Camera API specification — version 1

All paths below are relative to `/api/v1/camera`. Send opaque login credentials only in `Authorization: Bearer …`. JSON input rejects unknown fields, nonfinite numbers and boolean substitutes. Exact machine-readable request schemas are exported from `backend/app/camera_contracts.py` into `shared/contracts/openapi.json`.

## Human viewer endpoints

Only active, property-scoped administrators and property managers may call viewer endpoints. Residents, workers and integration accounts receive 403. A successful login alone is insufficient to start viewing: the robot policy must be enabled, the caller must have an explicit unexpired per-robot grant, and the bound publisher must have a current eligible heartbeat.

| Method | Path | Result |
| --- | --- | --- |
| GET | `/robots/{robot_id}/status` | Read-only connection status, truthful availability/reason, last connection time or null, robot identity, target profile, policy and own permissions. **Does not create media demand.** |
| POST | `/robots/{robot_id}/sessions` | Explicit start, 201; no command/media body. Returns bounded session ID, expiry, heartbeat interval and `ice_servers:[]`. |
| POST | `/sessions/{session_id}/heartbeat` | Refreshes only an active viewing session, returning current state; does not extend its absolute lifetime. |
| DELETE | `/sessions/{session_id}` | Idempotently closes the owner's session and discards signaling SDP. |
| POST | `/sessions/{session_id}/offer` | `{"sdp":"<complete receive-only video offer>"}`; one offer per viewing session; returns pending. |
| GET | `/sessions/{session_id}/answer` | `status:pending|ready|closed`; a ready result includes answer `sdp` and nullable current `frame` telemetry. |
| POST | `/sessions/{session_id}/evidence` | `{"captured_at":"<exact current frame timestamp>"}`; 202 requested metadata, requiring explicit evidence policy and grant. No image accepted. |
| GET | `/evidence/{evidence_id}` | Authorized evidence metadata, actual `image_available` and storage status. |
| GET | `/evidence/{evidence_id}/image` | Authenticated scoped single-image JPEG response; never a public camera URL. |
| GET | `/robots/{robot_id}/history` | Most recent 100 sessions: admin sees scoped robot history; manager sees own sessions. No raw SDP or bearer values. |

An unknown or foreign robot/session is 404. Denied authority is 403. Offline/start conflicts, already-used offers, policy revision conflicts and closed session writes are 409. Invalid timestamps/media/scopes/payloads are 422. Too many pending evidence requests returns 429.

Session limits: 45-second heartbeat deadline; suggested browser heartbeat every 15 seconds; ten-minute absolute maximum; at most eight active viewers per robot and three per human account. Cleanup runs every five seconds and on camera API activity. Logout, expired originating authentication, account disablement, membership/grant revocation, policy changes and publisher loss close authorization. A browser may not renew or auto-restart an expired viewing session without a new explicit action.

The viewer checks decoded-frame freshness separately from these server leases. A fresh publisher heartbeat does not establish decoded media freshness. On loss, clear visible video so its last frame cannot remain labelled live. Server frame telemetry expires after three seconds. Missing clock synchronization clears latency; missing frame association suppresses overlays. GET answer prefers fresh per-session frame metadata. Global publisher heartbeat frame fallback deliberately clears RTP timestamp and detections, because one source can produce a different RTP timestamp base for each peer.

## Administrator configuration

`PUT /robots/{robot_id}/policy` accepts:

```json
{
  "enabled": false,
  "evidence_enabled": false,
  "overlay_enabled": false,
  "privacy_revision": "approved-revision",
  "publisher_user_id": "existing-scoped-integration-user-id",
  "device_id": "stable-camera-device-id",
  "revision": 0
}
```

All operational flags default false. `revision` is an optimistic fence: submit the last read revision, zero if none; the response increments it. A write closes current viewing sessions. The publisher must be an active integration user belonging to the same property. A privacy revision identifies the configuration the publisher must enforce; writing it does not implement physical redaction. The saved policy and publisher demand carry `privacy_scope` with `floor_id`, immutable `map_revision`, restricted-zone IDs/kinds/polygons and a `configuration_digest`. Changes to the floor map revision or restricted-zone geometry fail closed until an administrator reconfirms a new policy revision.

`PUT /robots/{robot_id}/grants/{user_id}` accepts `enabled`, `evidence_allowed` (default false) and timezone-aware `expires_at`. Enabled expiry must be in the future and within eight hours. The target must be an active administrator/property manager in this property. Disabling a grant closes its active sessions. Administrative privilege does not implicitly grant self viewing access.

## Publisher-only endpoints

The dedicated integration identity must match the policy's `publisher_user_id`, property and device binding. Publisher endpoints neither expose a public camera URL nor authorize robot operation.

| Method | Path | Meaning |
| --- | --- | --- |
| POST | `/publisher/robots/{robot_id}/heartbeat` | `CameraPublisherHeartbeat`; reports genuine current source/authorization/privacy state and optional measured frame metadata. |
| GET | `/publisher/robots/{robot_id}/demand` | `transmission_required`, active viewer count, maximum 15-second lease, current policy/privacy revisions, 640×480/15 target, sessions with offers and pending evidence requests. Poll every two seconds. |
| POST | `/publisher/sessions/{session_id}/frame` | Peer-specific fresh `CameraFrame` metadata after answer negotiation; RTP association must match this peer's actual encoded frame before overlay rendering. |
| POST | `/publisher/sessions/{session_id}/answer` | `CameraSDP`; stores one complete video-only send-only answer for an active session. |
| POST | `/publisher/sessions/{session_id}/evidence/{evidence_id}/image` | Multipart `file` JPEG/PNG ≤2 MiB / ≤640×480 plus exact `frame_id`, `captured_at`; validates pending request and authority, sanitizes RGB JPEG to private runtime storage and acknowledges capture. |
| POST | `/publisher/sessions/{session_id}/evidence-receipt` | `CameraEvidenceReceipt`; acknowledges a pending authorized request as captured or failed. Captured requires fresh timestamp, matching frame ID and SHA-256. Stores receipt metadata only. |

Heartbeats require `device_id`, `publisher_instance_id`, `policy_revision`, `privacy_revision`, `camera_connected`, `privacy_enforced`, `authorized_inspection`; optional `frame` defaults null. Only one fresh publisher instance can own a robot. A different instance receives 409 while the prior 15-second publisher lease is fresh. After it expires, a new instance may take over and old sessions close. A bound device change needs a new explicit policy revision.

`CameraFrame` requires `frame_id`, timezone-aware `captured_at`, dimensions (width ≤640, height ≤480), optional measured FPS ≤15, optional latency ≤10000 ms, `clock_synchronized` (default false), optional unsigned 32-bit `rtp_timestamp` and at most 100 normalized `CameraDetection` records. Rectangle fields must fit inside [0,1]. There is no field for image bytes or audio.

Evidence requests in demand have `id`, `session_id`, `robot_id`, `user_id`, `frame_id`, `requested_at`, `captured_at`, `privacy_revision` and `status:"requested"`. They expire after 30 seconds; at most three remain pending per session. Match the requested frame exactly or return failed. A receipt is `evidence_request_id`, `status:"captured"|"failed"`, nullable actual `captured_at`, matching `frame_id`, lower-case 64-character `sha256`, and nullable bounded `failure_reason`. The response `storage_status:"publisher_retained"` is publisher attestation, not a downloadable application asset. A separately successful bounded image upload changes storage to application-managed and enables authenticated `GET /evidence/{id}/image`. A receipt alone never sets `image_available:true`.

## Media and deployment constraints

SDP is bounded to 65,536 characters, requires one video media section and SHA-256 DTLS fingerprint, and rejects audio, application/datachannel and incorrect directions. Version 1 exchanges complete ICE-gathered offers/answers; it has no trickle ICE API. Default `ice_servers` is empty. A future remote deployment must explicitly review HTTPS and trusted TURN configuration; browser-accessible direct camera URLs, token-bearing URLs and default third-party relays are absent.

Media travels by authenticated negotiated video-only WebRTC peers, outside the API JSON channel. The application does not transcode, record or upload continuous video. Its separate explicit single-image evidence upload is bounded and authenticated; it decodes/re-encodes to strip EXIF and stores no continuous frame history. The publisher must enforce the bounded demand lease locally even if the browser, API host or network disappears. Peer shutdown never stops the separate inference pipeline.
