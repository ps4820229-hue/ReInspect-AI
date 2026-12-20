# Simulator guide

The default `ROBOT_MODE=simulation` starts one local asynchronous simulator task in FastAPI. It advances a virtual robot on the waypoint graph in `backend/app/geometry.py`; it does not run ROS, contact hardware or operate a motor. The default property, map, robot and residents are fictional demonstration fixtures.

## Acceptance workflow

1. Start the application and sign in to the resident interface with locally generated credentials.
2. Report a corridor obstruction at Corridor A, with an optional recorded photograph. No mission is created.
3. Sign in to the manager interface in another tab, review the request and create an inspection intent for that work order.
4. Explicitly approve the intent. The virtual robot follows its walkable route; on completion the simulator submits an inspection through the normal ingestion service and stores labelled simulated evidence.
5. Assign a technician and record completed work. Request and approve a reinspection while the obstacle remains present: the work order reopens.
6. Mark the fictional obstacle absent in demo scenario controls. Record the repair and approve another reinspection. Fresh supported evidence advances to verified, awaiting a manager's confirmation.
7. Confirm resolution with a reason. The resident receives the final update and can review their request timeline/leave feedback.

The same path is tested in `tests/test_system.py::test_flagship_17_steps`. Evidence, missions, work-order history, notifications and final state survive a backend restart.

## Scenario controls

Manager-only `PUT /api/v1/demo/scenario` takes `{obstacle_present,scenario,speed}`. Scenarios are `normal`, `blocked`, `offline`, `failure`, `camera_unavailable`, `uncertain` and `viewpoint_mismatch`; speed ranges from 0.5 to 10. These values affect only virtual fixtures. Interrupted missions fail with reasons and never silently replay after reconnection. Camera/quality failures produce human-review outcomes rather than closure.

Cleaning schedules create pending approval intents once per day in the property's saved time zone. A disabled cleaning capability suppresses schedule admission. Completed cleaning records mean simulated checkpoint visits, not physical cleaned area; missed checkpoints/recovery intent remain distinguishable. No actual area coverage percentage is fabricated.

Use `.venv/bin/python demo/populate-demo.py` on the default port to add two fictional resident requests through the real API; it creates no mission. Use `./scripts/reset-demo.sh` only when a workflow reset is intended; it asks for the exact confirmation `RESET ZYNK DEMO` and preserves accounts/configuration/uploads. Setting `REINSPECT_SIMULATOR=false` disables the background loop for deterministic API tests.
