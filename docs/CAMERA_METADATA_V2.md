# Camera correlation metadata v2

This additive software interface supports the Jetson publisher's **actual outgoing RTP timestamps**, including its randomized sender offset. It does not accept input PyAV PTS as proof of the browser's RTP association. Existing v1 policy, grant, heartbeat, demand, signaling, evidence and stop endpoints retain their URLs and request schemas.

## Publisher

After the existing heartbeat binds an integration identity, device, property and `publisher_instance_id`, and after a viewer's existing v1 offer/answer exchange:

`POST /api/v2/camera/publisher/sessions/{session_id}/frames`

Use the same existing authenticated integration identity. The body is `CameraFrameBatch` in `shared/contracts/v2/camera-frame-batch.schema.json`. Supply 1–30 frames and the **same publisher boot ID as the active heartbeat**. Each frame carries all existing `CameraFrame` properties plus `publisher_sequence` and a required non-null `rtp_timestamp`. `clock_synchronized` must be the boolean `true`; the sender must verify clock synchronization before asserting it. UTC capture timestamps must be timezone aware and no more than three seconds old (existing limited future-clock tolerance remains). A fresh browser-verified `captureTime` remains an independent viewing fallback when this UTC correlation is unavailable; do not invent UTC accuracy.

The outgoing sequence is monotonic for each peer/session within the publisher boot. Timestamp order can differ from arrival order. A retry of exactly the same frame is idempotent while it remains in the bounded ring. Conflicting frame IDs, capture timestamps, RTP timestamps or sequence IDs are rejected with 409. Sequences outside the bounded reorder window are rejected. After ambiguous POST failure, retry the identical payload, not modified capture metadata. The API cursor is receipt order; it is **not** the publisher sequence or RTP timestamp. RTP wrap-around is supported by exact integer equality rather than timestamp magnitude comparison.

Default video remains 640×480 at a target of 15 FPS, no audio. Batch only to reduce overhead; publish correlation metadata promptly, ideally before media reaches the browser. Capturing, local AI, camera acquisition and outgoing RTP instrumentation remain Codex 1's responsibility. This application does not open camera devices.

## Viewer

`GET /api/v2/camera/sessions/{session_id}/frames?after={cursor}&wait_ms=750`

Only the administrator/manager who owns this still-authorized viewing session can read it. Residents, workers and integration identities cannot read it. Use ordinary existing authentication, never a token in the URL. Response uses `Cache-Control: no-store`; see `camera-frame-history.schema.json`.

Prefer the shared viewer’s serial bounded long-poll: `wait_ms=750` returns immediately when a new receipt cursor appears, otherwise waits up to 750 ms, checking every 25 ms. Only one request is outstanding; the viewer schedules its next request 25 ms after the previous response. Requests without `wait_ms` remain immediate and can poll serially at the returned `poll_interval_ms` (250 ms). Long-polling uses ordinary authenticated fetch, never URL credentials, and repeats all existing session/privacy/lease checks during the wait. Merge by receipt cursor, retain the active publisher boot only, and match the displayed decoded browser `rtpTimestamp` to exactly one entry. Frame history is bounded to 90 entries and three seconds on the backend; the shared viewer further rejects UTC captures aged 2.5 seconds and decoded display callbacks aged two seconds. Returned stale metadata is omitted. The returned cursor still advances past omitted records. Delayed/out-of-order metadata can qualify the **currently displayed** frame; it cannot make a previously displayed, unmatched frame live. There is no unbounded SSE/socket or per-viewer camera reopen.

The shared viewer retains the v1 latest-frame fallback for legacy publishers. It uses that entry only if clock-qualified and exactly associated with the displayed decoded RTP timestamp. A valid browser-provided `captureTime`, in the browser performance clock, can prove fresh video without RTP metadata. Overlays and evidence controls still require an exact frame match. Invalid or old browser capture clocks fail closed even when metadata exists. No detections are shown against an unrelated latest frame.

The existing explicit `POST /api/v1/camera/sessions/{id}/evidence` also accepts a uniquely identified, still-fresh timestamp from this session's current-boot ring. This preserves its original schema and all evidence grants/privacy/storage checks. It does not authorize automatic AI evidence ingestion. Version 2 rejects conflicting capture timestamps within a peer’s retained metadata. Ambiguous equal timestamps and disagreement with the legacy current-frame identity fail closed.

## Lifecycle and privacy

The existing camera policy, privacy digest, property binding, user grant, login session, publisher lease and viewer heartbeat checks run before metadata access. Revocation, logout, expiry, privacy changes, publisher restart or disconnect close the session. Closing clears transient frame metadata, SDP and the bounded ring while preserving the existing audit history. No database schema migration is needed; the ring uses the existing private `camera_session` JSON. Rollback to v1 ignores the added keys; no records or endpoints are deleted.

Overlay-disabled property policies strip all returned detections. The UI never starts media or metadata polling from dashboard mounting: polling starts only after the explicit View live camera session creation. Local AI remains independent of viewing. No physical motion command is introduced.

## Acceptance boundary

Software tests cover authorization, stale/naive timestamps, boot mismatch, out-of-order/retry handling, RTP rollover equality, bounded retention, expiry/revocation cleanup, evidence association and v1 regression. Physical sender timestamp instrumentation, real private ICE routing, clock accuracy and simultaneous authorized browser playback require the Jetson and are not claimed as completed by software checks.
