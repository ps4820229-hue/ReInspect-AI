# Final remaining issues and verification limits

Physical operation remains disabled. The unresolved Arduino communication issue and Codex 1's independent Jetson/ROS integration are blocking hardware dependencies, not completed functions.

- ROS `/scan`, `/map`, `/odom`, `/tf` and `/tf_static` are expected interface categories, **not observed topic discovery**. Exact names, types, frames, timing, QoS and compatible SLAM serialization need Codex 1 confirmation.
- Live camera video and mapping/pose ingestion transports are absent. Current views correctly show unavailable data. Read-only schemas, scope/frame/freshness checks and recorded-data renderers are implemented and tested separately.
- In-memory control works only for explicitly labelled isolated fixtures in an opted-in non-production process. Production inventory cannot acquire it. Process-exclusive ownership, originating-session checks and independent memory watchdogs were software-tested; they are not physical controller certification.
- Physical navigation, cleaning efficacy, cargo loading mechanics, physical emergency-stop response and controller braking have not been tested or enabled.
- Native browser zoom and physical-device PWA installation remain manual checks. Responsive CSS viewport checks and application map zoom do not establish these results.
- SMTP requires actual configured service credentials and a verified delivery test. SMS delivery remains unimplemented. No external message was sent during this audit.
- No genuine apartment/contact/commissioning information was invented. Existing resident/worker access states remain unchanged unless an explicitly authorised manager completes their real verification workflow.

The final source includes frontend applications, backend, migrations, simulator, safe fleet boundary and AI contracts. Current test counts and package validation are recorded separately in `END_TO_END_TEST_RESULTS.md`. Earlier reports remain historical; use the ecosystem report for the current scope.
# On-demand camera update — 20 December 2026

The shared camera viewer, access configuration, authenticated WebRTC signaling,
bounded session cleanup, audit history and private one-shot evidence storage are
implemented. See `CAMERA_ACCESS_TEST_RESULTS.md` for current verification and the
distinction between tested software transport and unverified physical operation.
Earlier camera-placeholder descriptions in historical reports are superseded.

Codex 1 still supplies the existing Jetson acquisition/privacy integration, actual
encoded-frame timestamp association and detections. No physical stream is
connected or fabricated. Browsers without trustworthy capture-age metadata keep
unverified frames hidden. Higher-quality profiles remain unavailable pending
measured support. Camera integration does not enable physical dispatch/control.
