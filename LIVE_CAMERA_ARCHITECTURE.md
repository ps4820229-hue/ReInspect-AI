# On-demand live camera architecture

## Scope and hardware boundary

The camera is a **FINGERS 1080 Hi-Res USB webcam**, attached to an **NVIDIA Jetson Orin Nano 8 GB**. This integration adds no RealSense dependency, depth camera assumption, microphone, motor command, ROS command, serial operation or camera-opening process. The ReInspect application hosts authenticated control-plane APIs and a shared browser viewer. Codex 1 connects the existing Jetson acquisition/inference service to the publisher contract.

The camera has one acquisition owner. During authorized inspection the existing local AI pipeline continues consuming that source whether there are zero, one or several viewers. Viewer creation attaches a bounded, privacy-processed video branch. Closing its last peer releases only the media branch. It must never close the acquisition source, stop inference, pause navigation or restart the AI service.

## Data flow

```mermaid
flowchart LR
  USB[FINGERS USB camera] --> CAP[Existing single acquisition owner]
  CAP --> AI[Existing local AI inference]
  CAP --> PRIV[Privacy gate and redaction]
  PRIV --> HUB[Latest-frame shared hub]
  HUB --> RTC[Video-only WebRTC peers]
  RTC --> UI[Explicitly started browser viewer]
  API[ReInspect authenticated session / policy / grants] <--> PUB[Jetson publisher control loop]
  PUB --> RTC
  UI <--> API
```

No dashboard route creates a viewing session or peer connection automatically. An authorized user selects **View live camera**; the API validates the active login, role, property membership, per-robot grant, configured policy and a fresh publisher report. The browser offers a receive-only video connection. The publisher polls authenticated demand, answers the offer, and sends video only while demand is valid. SDP is signaling metadata, not a bearer credential or a public stream URL.

Default media profile is **640×480 at no more than 15 FPS**. The current contract deliberately does not offer higher profiles: they require measured device capacity and a reviewed contract extension. Frame queues retain one frame per consumer and discard older work. Inference and navigation take priority: skip or terminate streaming when resource budget is unavailable.

## Independent authorization and cleanup

Administrator status or property-manager status alone is insufficient. An administrator configures an explicit expiring robot/user grant and a disabled-by-default robot policy bound to one integration account/device. Residents and workers are denied by the backend. The publisher identity cannot view through a human session; a human cannot impersonate the publisher.

Viewing sessions bind to the originating login session. They have an absolute lifetime of ten minutes and a 45-second viewer heartbeat deadline. A server-side janitor rechecks session expiry, logout, active membership, permissions, policy revision and publisher freshness. The UI closes on stop, unmount, hidden tab, lost connection, logout and inactivity; cleanup does not rely on a browser unload request succeeding. A publisher obtains a **maximum 15-second transmission lease**, polls every two seconds and runs an independent local watchdog. Failed authorization/network/policy checks close its peers. It must not reconnect or transmit indefinitely using a cached demand response.

Several authorized viewers may share a robot. Each browser owns a separate expiring peer; all peers read from the same acquisition source. One viewer leaving cannot interrupt others. Zero remaining viewers means zero video peers/transmission, with local inference unchanged.

## Privacy, evidence and audit

Policy revision and privacy revision are explicit fences. The publisher must apply the configured property privacy zones/redaction rules before offering any frame to the media hub or evidence adapter. Unknown position, stale zone configuration or missing transforms must fail closed whenever the policy requires them. The server cannot inspect encrypted WebRTC video and cannot independently prove redaction; `privacy_enforced:true` is a publisher attestation that must be backed by Codex 1 acceptance tests. Configuration of a revision is not evidence that redaction is implemented.

No continuous video recording/upload occurs. Evidence is a separate explicit user action, requiring both grant and policy permission and a currently valid viewing session. The API records an evidence request and accepts a publisher result referring to the exact frame and its SHA-256. A receipt alone is **metadata**, not a stored image. The authorized publisher may separately upload that one requested privacy-processed JPEG/PNG through the bounded evidence upload endpoint. The server decodes/re-encodes it to strip metadata, stores it in private runtime storage, and serves it only through authenticated scoped access. Until a publisher evidence adapter is configured, it returns a truthful failure. No arbitrary browser canvas image is accepted as robot evidence.

Session start/stop/timeout, policy/grant changes and evidence actions are audited without bearer tokens, raw SDP or image bytes. Active signaling buffers have bounded session lifetimes; historical audit records remain subject to deployment retention policy. Existing property privacy restrictions remain in force.

## Truthful video state

An attached webcam, camera-available flag or healthy AI service does not establish a live video connection. Publisher freshness and browser decoded-frame freshness are checked independently. On stalled/expired media the viewer clears/detaches the previous frame, displays **Camera offline / Live viewing unavailable**, and shows the last connection time when known. FPS is derived from measured decoded frames or genuine publisher measurements; latency remains unavailable unless its measurement/timebase is valid. Detections are rendered only when associated with the displayed frame, never from unrelated latest inference data.

## Deployment and remaining physical acceptance

Only the authenticated API is served by this application. No unauthenticated MJPEG/RTSP URL is exposed. Remote deployment requires HTTPS/WSS and reviewed ICE/TURN connectivity with ephemeral credentials; no public STUN/TURN service is enabled by default. Media is video-only. Existing physical dispatch restrictions remain unchanged.

The standalone publisher reference in `integrations/camera-publisher/` performs no camera access and imports no AI model. Its dependency-free tests cover fan-out, stale/replayed frames, privacy revision changes, first/last viewers and watchdog closure. Optional aiortc tests use a clearly identified software frame source; these do not attest to USB camera, Jetson codec, network latency, physical privacy-mask correctness or device performance. Those require on-device acceptance by Codex 1.

Standards references: [W3C WebRTC](https://www.w3.org/TR/webrtc/) defines receive-only transceivers and receiver statistics; [aiortc media helpers](https://aiortc.readthedocs.io/en/stable/helpers.html) documents relaying one source to consumers. The supplied bounded hub makes ownership, privacy and stale-frame behavior explicit.
