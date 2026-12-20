# Camera access and integration verification

Date: 20 December 2026. All camera tests use isolated storage and software frame
fixtures. No USB device, Jetson, microphone, serial port or physical robot was accessed.

## Executed checks

| Check | Result |
| --- | --- |
| Full backend regression suite | 398 passed; one existing Starlette deprecation warning |
| Camera backend authorization, lifecycle, signaling and evidence suite | 31 passed |
| JavaScript regression suite, including five camera freshness/statistics checks | 54 passed |
| Standalone publisher reference, including actual two-viewer WebRTC media | 14 passed |
| TypeScript type checking | Passed |
| Administrator, manager, resident and worker production builds | Passed |
| Camera layouts: six surfaces × three widths × two themes | 36 passed |

Detailed results are recorded in `verification/camera/test-summary.json`.
Fresh extracted setup, type checking and all four builds also passed. The local
upgrade preserved all 49 non-session database tables exactly (29 existing rows),
with zero foreign-key violations; 16 four-role login/frontend/access/logout HTTP
checks passed. The regression run also exposed two pre-existing telemetry tests
that constructed future timestamps at collection time; they now generate those
samples at execution time so longer runs do not outlive their future offsets.
All 31 camera backend tests passed again from the extracted source, and 257
runtime source/build files matched the final release payload exactly after the
last responsive CSS adjustment. See `verification/camera/fresh-extraction.json`
and `fresh-source-match.json`.

## What the camera tests establish

- Page/status reads create no viewing session or media demand. The browser test
  database contained policy/grant/publisher records and **zero camera sessions**
  before the explicit View live camera action.
- Residents, workers, integration identities and unauthenticated callers cannot
  use human viewing endpoints. Property scope, explicit grants, account state,
  originating login expiry, publisher binding and privacy revisions are enforced.
- First/last viewer demand, independent viewer removal, session heartbeat and
  absolute expiry, logout, revocation and changed privacy zones fail closed.
- Video-only receive/send SDP is required; audio and data media sections are
  refused. No browser `getUserMedia` call, audio transceiver or camera-open API
  is present in the implementation.
- Concurrent stale heartbeat updates cannot revive a stopped viewing session.
- Missing/stale frames and unqualified clocks do not produce fabricated FPS,
  latency, detections or a live image. Overlay association requires matching
  per-peer RTP frame identity.
- Explicit evidence requests require separate permission. Upload tests exercised
  real fixture image bytes, size/geometry bounds, exact frame identity, metadata
  stripping, authenticated download and denial following grant revocation.
- Two actual local aiortc receivers decoded 640×480 video from one shared software
  source. Removing one viewer left the other working. Removing both left the
  source running. Source image timestamps remained untouched. No remote ICE
  server, webcam or model was involved.
- Publisher tests cover bounded one-frame queues, stale/replayed frame rejection,
  privacy changes, first/last viewers, watchdog expiry and demand responses that
  arrive after their transmission lease expired.

## Browser observations and limits

All requested administrator and manager mounting locations were inspected.
The mapping camera is in the **Mapping** tab. Responsive checks used actual CSS
viewport widths 320, 768 and 1366 in light/dark themes, with no page overflow,
sub-16px camera form controls, visible video without starting, or error alerts.
Narrow-screen camera action buttons were corrected to full-width controls.
Screenshots are in `screenshots/camera/`; layout records are in
`verification/camera/browser-layout.json`.

An explicitly identified software-only publisher completed browser offer/answer
negotiation through the actual API. This publisher/browser combination did not
provide capture-age proof or per-peer encoded RTP metadata, so the viewer kept
the image hidden, reported unavailable freshness, and ended the session. This is
a tested refusal path, **not** a successful browser live-image acceptance test.
The optional two-peer test verifies media transport independently. Codex 1 must
supply actual encoded-frame timestamp association (or a browser-supported capture
time) for verified live display, and aligned detection metadata for overlays.
Fullscreen and capture controls were inspected in their disabled offline state;
their physical live-stream interaction is not claimed as verified here.

## Hardware acceptance still required

Actual FINGERS webcam acquisition, Jetson ARM codec compatibility, camera unplug
behavior, physical privacy masking/localization, resource prioritization under
AI/navigation load, genuine FPS/latency, real detection alignment and deployment
HTTPS/TURN connectivity remain Codex 1/on-device acceptance checks. The application
does not assert that a physical camera is online, redaction is proven, or 15 FPS
has been achieved. Higher-quality streaming is intentionally unavailable until
supported and measured. Local AI remains outside every viewer lifecycle method.

The application server adds no new dependencies or schema migration. Camera
records use the existing property-scoped management-record schema. Optional media
tests used aiortc 1.14.0, PyAV 16.1.0 and pyOpenSSL 25.3.0 in a separate environment;
no TLS/DTLS settings or verification protections were weakened.
