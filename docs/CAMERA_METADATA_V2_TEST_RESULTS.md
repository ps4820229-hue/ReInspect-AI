# Camera metadata v2 software verification

Date: 2026-12-20. All HTTP checks use disposable pytest storage and authenticated fixture identities. No physical camera, robot or motor is opened or commanded. Fixture detections and captured timestamps are test inputs only.

## Checks

- Existing camera access/signaling/evidence suite preserved: camera policy off by default; explicit admin/manager grants; resident/worker denial; privacy digest changes; logout/expiry/revocation; video-only SDP; first/last viewer demand; stale-frame omission; private evidence receipt/upload/retrieval; compare-and-swap stop protection.
- New metadata history accepts fresh synchronized UTC capture metadata only from the current boot of the explicitly bound publisher and an already negotiated session. Wrong boot, stale/naive timestamps, non-strict booleans, absent RTP timestamps, invalid cursor/wait bounds and duplicate/conflicting identities are rejected.
- Receipt cursors preserve arrival order while allowing capture metadata to arrive out of order. Exact retries do not create extra entries. Retention is bounded to 90 entries and stale entries are omitted.
- Session ownership is enforced independently for each authorized viewer. The same capture can have different exact outgoing RTP origins on different peers; each peer sees its own history only. Stopping one session leaves the other authorized session active.
- Long-polling wakes when a new frame cursor appears, times out within its bound, and closes on permission revocation during the wait. A publisher boot restart closes and clears old metadata; metadata cannot revive a closed viewing session.
- Property overlay policy strips detections. Explicit evidence capture can associate the uniquely matched still-fresh historical frame. Revocation closes the existing evidence request boundary.
- JavaScript verifies exact outgoing RTP equality across wrap-around, publisher boot mismatch, stale/ambiguous/unsynchronized metadata rejection, bounded merge, delayed metadata association only with the currently displayed frame, verified browser captureTime fallback, frozen display expiry and unavailable negative inferred latency.

## Commands

```sh
.venv/bin/python -m pytest tests/test_camera_v2.py tests/test_camera_access.py -q
node --test tests/camera-state.test.mjs
npm run typecheck
npm run build
```

Result: **42 backend camera tests passed** (31 existing camera checks plus 11 new versioned metadata checks), **10 camera-specific JavaScript tests passed**, all four application builds passed, and TypeScript checking passed. The combined backend camera run completed in 41.98 seconds. Existing Vite bundle-size notices and the existing Starlette/AnyIO deprecation warning remain non-fatal.

## Pending physical acceptance

These tests do not establish the Jetson's clock accuracy, real FINGERS camera capture timestamps, encoded sender RTP instrumentation, private ICE/UDP reachability, simultaneous physical video in two authorized browsers, privacy-zone enforcement on actual localized captures or measured physical stream FPS/latency. Complete those checks with Codex 1 using the actual registered device and protected private transport. Live software status continues to display unavailable until genuine qualified input arrives.
