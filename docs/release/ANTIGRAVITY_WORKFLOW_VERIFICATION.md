# Application workflow verification

Verified 2026-12-20T17:42:34.446934+05:30. **12 targeted tests passed**, with zero failures, errors or skips (13.36 seconds). This run reuses 10 existing meaningful workflow cases and adds two role-boundary cases; it does not repeat the broad application suite.

All records and photographs are synthetic fixtures in a fresh disposable pytest database. No operational database, running QA database, hardware transport, deployment, service configuration or UI was changed. Physical dispatch and live connection flags remained false.

## Verified behavior

- Resident photograph complaint → manager review and assignment → worker assignment notice → accept/start → completion photograph → independent manager verification → closure → resident resolution notice → reopen.
- Private complaint/evidence boundaries and resident notification read/delete/undo persistence.
- Material requests and notices; preparation and mock inbound journey; explicit loading and authenticated receipt; duplicate protection; unverified payload refusal; shortage handling; publisher permission denial; five separately confirmed recurring trips; failed-trip pause and cancellation history.
- Resident and worker were each denied administrator control inventory reads, grant writes, fixture commissioning, lease acquisition, command submission and stop requests. The same requests with a forged administrator application header were also denied: **24 HTTP 403 assertions**, with no new leases, audits, management records or missions.

## Exact passing tests

- `tests/test_antigravity_role_boundary.py::test_resident_and_worker_cannot_read_write_or_acquire_administrator_robot_control[resident]`
- `tests/test_antigravity_role_boundary.py::test_resident_and_worker_cannot_read_write_or_acquire_administrator_robot_control[worker]`
- `tests/test_worker_workflows.py::test_complete_ecosystem_worker_repair_human_verification_and_resident_resolution`
- `tests/test_resident_workflows.py::test_resident_cannot_see_other_requests_or_operate_manager_or_fleet`
- `tests/test_resident_workflows.py::test_notifications_bulk_read_delete_undo_persist_and_preserve_request`
- `tests/test_delivery.py::test_material_request_is_one_linked_record_and_has_scoped_notices`
- `tests/test_delivery.py::test_complete_mock_journey_manual_loading_authenticated_receipt_and_no_duplicate`
- `tests/test_delivery.py::test_unsupported_materials_and_unverified_payload_block_scheduling`
- `tests/test_delivery_audit.py::test_manual_short_handoff_records_discrepancy_without_false_completion`
- `tests/test_delivery_audit.py::test_authenticated_read_only_publisher_cannot_authorise_delivery_events`
- `tests/test_workflow_scheduling.py::test_five_full_trips_require_five_loading_and_receipt_confirmations`
- `tests/test_workflow_scheduling.py::test_failed_trip_pauses_future_and_cancel_keeps_completed_receipts`

## Existing artifact snapshot

These SHA-256 values identify the four files present when this report was generated. The backend test run does not execute the APK/EXE or certify that the newly added test and report have already been included in these archives.

| Artifact | SHA-256 |
| --- | --- |
| ReInspect-Android.apk | `725b19c8459d3ae5052ee251a74d574980affa27408d0b6aeab6a9770d289b4d` |
| ReInspect-Windows-Setup.exe | `82b6a6a5c0a937ffcbe7137c363eca12c2f16435721df4e286c0375c4a51905b` |
| ReInspect-Linux.zip | `17a83ff42a6573dccf3d42827aaad4029a8950e71e805dfa51d3282726872928` |
| ReInspect-GitHub-Source.zip | `b19547b1fe7fc0b9718d1f2facf24e613cb98e1e7d5903f47a22cdf3ca56b1ff` |

## Limits

Delivery completion in these cases follows explicitly isolated mock fleet events and synthetic human confirmations. It is evidence of application state handling, not physical delivery or robot commissioning. Actual Jetson navigation, real loading/unloading, native Windows execution and physical handset behavior require their own acceptance checks. One upstream TestClient/AnyIO deprecation warning was emitted.

Machine-readable results: [workflow-results.json](../../verification/antigravity/workflow-results.json).
