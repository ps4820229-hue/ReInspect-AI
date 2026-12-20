# Material delivery architecture

The maintenance material workflow extends the existing worker support request. It does not introduce inventory, purchasing, billing or a second technician identity.

`SupportRequest(kind=materials)` has one uniquely linked `Delivery`. `DeliveryEvent` records state changes and provenance. The delivery references the existing property, ticket, assignment, requesting worker, shared checkpoints and optional fleet mission. Approved quantities, loader, pickup, destination, equipment and schedule are stored in its plan. Actual recipient confirmation is stored separately from preparation and arrival.

Manager configuration uses existing scoped `ManagementRecord` rows for material catalogue entries, delivery stations and robot cargo profiles. These declarations do not open a device connection or grant movement permission. Unknown measurements remain null. Optimistic delivery revisions prevent stale decisions from silently overwriting newer work.

The manager application provides `/manager/deliveries`: lifecycle views, search/filter/sort, review and quantity adjustment, configuration forms, eligibility explanations, exception handling, receipts and event history. The existing technician materials view directs material decisions to this page. Assistance and clarification remain part of the worker support workflow. Reports include stored delivery totals, categories, receipt duration, linked work orders and mission timestamp intervals; they are labelled separately from work-order date/floor/category filters.

The worker application uses the authenticated worker delivery endpoints. The requesting worker can inspect their requests, withdraw eligible requests, and confirm received quantities when receipt is actually available. A loading confirmation is separately restricted to the assigned approved loader. Residents receive sanitised maintenance progress notifications; they receive no transport or fleet controls.

Physical dispatch is disabled. The HTTP fleet-event receiver rejects otherwise authenticated integration publishers because physical fleet authority has not been commissioned. The internal state receiver is exercised with `isolated_mock` authority only in isolated tests. Read-only telemetry cannot produce delivery motion states. No local timer or invented pose advances a delivery.

Migration `c126d1900008` adds the two delivery tables and links existing material support records. It preserves previous support records. Ambiguous previous handoffs become `ON_HOLD`; migration never invents arrival, receipt or robot activity. Apply the full migration chain after a consistent backup using the documented startup process. Database downgrade requires restoring a consistent backup because event and receipt history must be retained.

See `DELIVERY_WORKFLOW.md`, `DELIVERY_API_CONTRACT.md`, `CARGO_HARDWARE_REQUIREMENTS.md`, `MISSION_COORDINATION.md` and `DELIVERY_TEST_RESULTS.md`.
