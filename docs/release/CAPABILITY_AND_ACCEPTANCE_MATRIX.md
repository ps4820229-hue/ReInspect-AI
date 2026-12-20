# Capability and acceptance matrix

Prepared 20 December 2026. Implementation and isolated software testing do not establish commissioned hardware operation. The dated live receiving-side report is the authority for its observation window; newer focused reports supersede changed interfaces.

| Capability | Implemented software | Current acceptance boundary |
| --- | --- | --- |
| Four role workspaces | Administrator, manager, resident and worker applications; shared backend and scoped records | All four build and run independently from packaged source; isolated regression and real-browser route coverage recorded in RELEASE_VALIDATION.md. |
| Property inventory | Property/building/floor configuration, equipment inventory and controlled memberships | Genuine BIT site configured privately; public packages contain no private operational database. |
| Maps and stations | Occupancy import, map revision editing/restoration, stations and workflow configuration | No calibrated physical pose, transforms or navigation acceptance is claimed. |
| Maintenance | Complaint, assignment, work evidence, verification, reopening and audit lifecycle | Software state/permission tests; no field service outcome benchmark. |
| Transportation | Repeated occurrences, approvals, loading/receipt/return and discrepancy guards | Software planning only; no payload, motor or physical cargo handling certification. |
| Jetson telemetry | Scoped authenticated CPU/GPU/memory/temperature/driver-health ingestion | Genuine new health measurements received; see ../../LIVE_INTEGRATION_ACCEPTANCE.md. |
| Raw LiDAR | Bounded laser-frame scan reception and polar rendering | Genuine raw packets received. No interpolation, localization or map alignment implied. New on-demand viewing changes are documented separately in ../../LIDAR_UI_TEST_RESULTS.md. |
| On-demand camera | Shared viewer, authenticated signaling, bounded grants, frame correlation and audit history | Actual brief admin/manager playback observed. Acceptance blocked by selected unapproved media route and intermittent publisher privacy qualification; no 15 FPS or sustained reliability claim. |
| AI observations and evidence | Versioned ingestion, bounded inspection authority and manager review | No genuine event received in the recorded live window; model precision/recall and privacy effectiveness unverified. |
| Desktop launcher | Branded splash, own background backend, single instance, health checks, graceful stop and browser fallback | Linux x86-64 isolated extraction/install/start/restart tests. Uses installed browser app mode; first launch needs dependency registry access. |
| Physical commissioning | Fail-closed dispatch and integration boundaries | Physical movement and autonomous navigation disabled. Hardware safety, transforms, motor control and field testing require separate authorisation and commissioning. |

See [technical documentation](TECHNICAL_DOCUMENTATION.md), [release validation](RELEASE_VALIDATION.md), [live integration acceptance](../../LIVE_INTEGRATION_ACCEPTANCE.md) and [existing-work disclosure](../../EXISTING_WORK_DISCLOSURE.md).
