# Robot control workspace

The existing administrator application now includes `/admin/control`. The workspace reuses administrator authentication, property memberships, equipment identities, themes and layout. A role check alone grants no control: each operator additionally needs an explicit, expiring grant for the selected robot.

Physical command output and live connection remain disabled. There is no serial, ROS, socket, HTTP control client, address parameter, transport plugin or path capable of reaching equipment in this implementation. Physical inventory always reports control unavailable, disconnected observations and unknown physical emergency-stop status. Browser stop requests are expressly separate from a physical emergency stop. Camera, scan, pose, localization and current occupancy-map panels remain unavailable; stored maps remain in the existing mapping workspace.

## Isolated adapter and authorization

`backend/app/control.py` contains a memory-only controller and exclusive-ownership state machine. The API in `backend/app/control_api.py` allows acquisition only when all these conditions hold:

1. An active administrator has an active, scoped property membership and an authenticated session.
2. That operator has an explicit, unexpired per-robot grant. Grants expire within eight hours and record the granting administrator.
3. The process has explicitly opted into `REINSPECT_CONTROL_ISOLATED=1`, its workspace is **not** `production`, and the robot's inventory provenance is exactly `isolated_control_fixture`.
4. A fixture-only commissioning record explicitly attests the memory controller and communication stop tests. This record is never physical commissioning evidence.
5. No queued/running autonomous mission or existing manual owner occupies that robot.

There is no public operation that changes a physical robot into an isolated fixture. Test fixtures are created in disposable storage; the existing primary workspace is untouched. The fixture flag cannot enable control in the primary production workspace. Creating or revoking an operator grant does not connect to equipment.

Grant and fixture commissioning records use the existing property-scoped `management_records` table. Leases exist in server memory only: restarting loses all ownership and zeroes both requested velocities. There is no schema migration or persistent motion command. A process-exclusive lock in the configured runtime directory permits only one isolated controller process; another worker fails closed. The lock is server managed, cannot name a device path, rejects symlinks and is released on shutdown/process exit. Audit records preserve grants, session acquisition and requested stops without logging credentials. The originating authentication session ID is bound to the lease; its token is never stored in control state.

## Input and stop behavior

| Input | Behavior |
| --- | --- |
| Shift | Hold to enable; a direction pressed without enable produces zero |
| W / Up | Forward request |
| S / Down | Reverse request |
| A / Left | Rotate-left request |
| D / Right | Rotate-right request |
| Space | Stop request, clears enable and direction |
| Escape | Stop and release exclusive ownership |
| Movement or Shift key release | Immediate stop request, clears held state |
| Pointer pad | Requires held enable; pointer release/cancel/capture loss requests stop |
| Window focus loss, form focus, hidden tab, offline event | Clear input and request stop; offline also releases ownership |
| Component unmount | Stop and release |

Operating keys inside input, select, textarea or editable fields are ignored. Focusing such a field requests a stop. OS auto-repeat cannot re-arm a stopped direction. After a stop, Shift must be pressed again; continuing to hold a previously pressed key never silently resumes motion. Direction and enable pointer inputs support separate held touches; one released pointer stops the whole request. Speed limits are 0.20 m/s linear and 0.50 rad/s angular; simultaneous translation and rotation are rejected.

The browser serializes ordinary heartbeat traffic, aborts a stalled control request after 450 ms, sends heartbeats every 100 ms and clears local held state before asynchronous stop requests. Every lease has a monotonic `hold_generation`; stopping advances it. A delayed pre-stop command cannot restart motion after the stop fence has been processed. Sequences must strictly increase, and command timestamps must be within 500 ms of server wall time and never in the future. Unsynchronized client clocks fail closed rather than inventing freshness.

## Independent deadlines

The memory controller enforces a 250 ms command deadline in its own daemon thread, independent of browser requests and the server watchdog. The server separately checks every 50 ms and releases control after 650 ms without an accepted heartbeat, at its immutable 60-second lease deadline, on revoked/expired authentication, lost user/property/grant authority, missing commissioning or queued/running autonomy. Authorization-check errors also stop and release. Heartbeats cannot extend the lease. Stop requests are owner-only and idempotently safe after expiry.

`assert_no_manual_control(robot_id)` is the autonomous authorization interlock. Mission approval calls it before authorization; the watchdog independently detects conflicting queued/running missions. These safeguards are software controls for the isolated adapter and do not establish physical safety certification. A real controller requires independently reviewed local motor interlocks, physical emergency stop and its own watchdog.

Application request routing cannot guarantee delivery after browser/network/process failure. That is why independently enforced deadlines are required. A network outage never relies on a successful browser stop message alone.

## API

All paths below begin `/api/v1/admin/control`, require an administrator bearer token and property scope, and keep physical output disabled. Request schemas are exported into `shared/contracts/control-*.schema.json`; exact contracts and hardware boundaries are in `JETSON_INTEGRATION_CONTRACT.md`.

| Method / path | Operation |
| --- | --- |
| GET `/robots` | Scoped identities, truthful observation/capability status, own grant and session occupancy |
| PUT `/robots/{robot_id}/grants/{operator_id}` | Explicitly enable/revoke an active property administrator's bounded grant |
| POST `/robots/{robot_id}/fixture-commissioning` | Fixture-only commissioning; physical inventory and production return 403 |
| POST `/robots/{robot_id}/sessions` | Acquire a stopped, exclusive, 60-second isolated lease; returns 201 |
| POST `/sessions/{session_id}/command` | Hold-gated, timestamped, sequenced memory request |
| POST `/sessions/{session_id}/stop` | Stop with reason; optional ownership release |

401 means authentication is invalid; 403 means wrong role or unsupported physical commissioning; 404 hides unrelated scope/session handles; 409 means interlock, ownership, expiry or stale command rejection; 422 means invalid shape, numeric bounds, grant expiry or operator selection. Resident, worker, manager and integration roles cannot access this administrator control API.

## Verification

`tests/test_control_workspace.py` exercises actual API authorization, grants, commissioning, exclusive ownership, stop fencing, stale sequences/timestamps, enable state, every stop reason, speed bounds, independent controller/server timeouts, session expiry, logout, membership/grant revocation, autonomous conflicts, physical-inventory/production restrictions and restart behavior using disposable database storage. `tests/operator-input.test.mjs` tests the exact reducer imported by the browser for all required keyboard directions, form suppression, key release, interruption and pointer enable behavior. The focused control suite passed 30 tests; the shared input reducer passed 7 Node tests. Final broader executed counts and browser inspection are recorded in the ecosystem end-to-end report. No physical equipment or hardware transport is tested.
