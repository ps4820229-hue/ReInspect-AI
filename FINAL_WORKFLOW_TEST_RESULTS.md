# Final workflow and integration test results

Current Jetson v2 update (20 December 2026): see `CODEX1_CONNECTION_REPLY.md` and `docs/JETSON_INTEGRATION_V2_TEST_RESULTS.md` for the deployed integration, restricted SSH/TLS, 576 backend checks, 20 encrypted-delivery checks and 318 browser cases. The report below records the preceding submission checkpoint.
20 December 2026. **425 backend tests passed**, with one upstream Starlette/AnyIO deprecation warning, in 250.32 seconds. **54 frontend tests passed**. **14 optional publisher tests passed**, including two real software WebRTC peers decoding a shared 640×480 source and independent teardown. TypeScript checking and all four production builds passed. These results use isolated software inputs; they establish no physical performance.

## Journey evidence

The backend suite uses temporary databases and separate authenticated TestClients. The browser audit used separate copied QA storage on loopback port 8810; genuine storage on 8790 was never used for workflow mutations. Synthetic records are explicitly labelled in QA screenshots.

| Required journey | Executed evidence | Result |
| --- | --- | --- |
| Administrator property/building/floor/robot setup | `test_ecosystem_completion.py::test_administrator_shared_configuration_creates_no_robot_connection`; scoped administrator workspace tests | Passed; creates configuration without a device connection. |
| Resident invitation, contact verification, approval | `test_final_ecosystem.py::test_complete_mandatory_25_step_ecosystem`, steps 1–3 | Passed; early access and approval bypass fail. |
| Worker invitation, contact verification, approval | Same test, steps 4–6 | Passed; binds the technician identity and rejects access before approval. |
| Complaint, manager review/assignment, worker notification and acceptance | Same test, steps 7–13 | Passed across independent resident/manager/worker accounts, with no duplicate work order or private management-note disclosure. |
| Materials request and manager delivery approval | Same test, steps 14–15; `test_delivery.py` | Passed; approval creates no physical mission. |
| Repair evidence and manager verification | Same test, steps 16–22 | Passed; pending review, manual review, still-present/reopen, corrected evidence, independent verification and closure persist. |
| Resident notification and feedback, worker history | Same test, steps 23–25 | Passed; resident sees closure and receives resolution notification; worker history retains both repairs. |
| Resident complaint reopening/reconsideration | `test_resident_workflows.py::test_resolved_reopen_feedback_rejected_reconsideration` | Passed, including ownership/status restrictions. |
| Repeated transport scheduling | All 13 `test_workflow_scheduling.py` cases | Passed; five trips require five loading/receipt confirmations, and cancel/failure/map/recurrence/reservation boundaries remain enforced. |
| Map saving/restoration | `test_mapping_lifecycle.py` | Passed; immutable restore, export/storage round trip, protected metadata and failed-write rollback. |
| Camera viewing permissions | `test_camera_access.py` | Passed; admin/manager policy and grants, resident/worker denial, expiry/revocation/privacy/signaling/evidence restrictions. Dashboard mount does not authorize transmission. |
| Administrator diagnostics | Three `test_admin_diagnostics.py` cases | Passed; administrator-only scoped projection, revoked membership and other-role denial. Existing manager-only health access remains unchanged. |
| Deployment utility safeguards | 24 `test_deployment_utilities.py` cases | Passed; TLS verification, redirects, token permissions, loopback/safety settings, DB preservation and process ownership. |

## Startup, preservation and compatibility

The curated source ZIP was extracted into a different isolated directory, then its own setup installed dependencies into a new virtual environment and npm workspace, typechecked, rebuilt all four apps and passed the freeze checker. Its own initializer, four-URL startup health check and clean shutdown passed on port 8812 without referring to the original runtime.

Fresh empty production provisioning was executed with a generated private password supplied to the interactive password reader; no secret was printed or written to a credentials file. The migrated workspace passed the new startup checks, all four HTTP application checks and clean shutdown on an isolated port. Primary service upgrade used a consistent private backup; user/property/complaint/ticket/robot/mission counts matched before and after. All four primary URLs were healthy after restart.

The connection validator also completed an actual loopback integration login, verified its active property scope, revoked its temporary session and confirmed no session remained. It sent no telemetry or publisher request.

The freeze checker passes **42 unchanged files and five unchanged authentication definitions**, relative to checkpoint `d3b9d4a`. The current administrator diagnostics endpoint is an additive presentation read; the publisher contract, shared exports and existing auth interfaces remain unchanged. No physical motion, continuous recording, microphone capture or external deployment was performed.

Machine-readable browser cases and sanitized command outputs are in `verification/submission/`. See FINAL_UI_AUDIT.md for UI scope, TESTING.md for commands, and REMAINING_BLOCKERS.md for remote/hardware acceptance that these results cannot establish.
