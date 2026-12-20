# Fleet integration boundary

Executable fleet adapters are included in `backend/app/adapters.py`; `fleet-adapter/` describes that boundary. `MockAdapter` labels demo payloads as simulated. The virtual fleet itself runs in `simulation.py`. `RecordedReplayAdapter` reads local JSONL, and `AcuNavOfflineAdapter` normalizes saved native SSE `{kind,msg}` envelopes. Neither offline adapter has a robot socket, ROS client or live HTTP robot transport. `connect()` and physical `dispatch()` always raise `PermissionError`.

ORBIT-style `{type,data}` messages and native saved `{kind,msg}` messages are different contracts. The adapter does not assume a command receipt means physical completion. Missing native battery and charging measurements stay null. Recorded poses older than five seconds are hidden; map ID/revision mismatches also hide the pose. Robot capture position and detected issue coordinates are separate values.

Managers may upload a saved SSE JSONL recording to `POST /api/v1/integrations/replay` using multipart `file` and `robot_id`. Limits are 512 KiB and 1–1,000 envelopes. Active queued/running virtual missions must first finish or be cancelled. Replay persists recorded telemetry and labels it `recorded`; it cannot approve simulated movement. Restore virtual state with `POST /api/v1/integrations/replay/restore` and `{robot_id}`. The sample `shared/fixtures/saved-sse-example.jsonl` contains fictional offline status only.

`ROBOT_MODE=simulation` runs the local virtual loop. `replay` and `acunav` disable that loop and remain offline. `PHYSICAL_DISPATCH_ENABLED` and `ALLOW_LIVE_CONNECTION` must be false; non-false values stop startup. The default helper binds loopback only. There are no joystick, velocity, PLC or actuator API routes.

No actual robot endpoint, confidential map or industrial installation is needed. A future commissioned bridge would be a separately authorized implementation with independently verified native semantics; this package supplies no physical enablement path. See `HARDWARE_COMMISSIONING.md`.
