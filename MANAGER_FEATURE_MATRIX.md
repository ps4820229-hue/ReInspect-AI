# Manager feature matrix

Status refers to this manager revision, not earlier delivery claims. “Complete” means the stated software behavior was exercised; it does not mean hardware is commissioned. See the test report for exact coverage.

| Area | Completed and tested | Partial / remaining |
|---|---|---|
| Navigation | 72/256px widths, 44px targets, centered industrial icon, vertical scrolling, persisted pin, all 13 links, themes, desktop/mobile layouts, keyboard search | Native browser zoom 80/100/125/150% still requires verification; no actual zoom change was available in the automation browser |
| Data integrity | Separate production DB, no fixture copying, unchanged manager password hash, startup/query validation, disabled replay/reset/approval | Model/service provenance admission must be implemented before opening production ingestion |
| Overview | Five linked metrics, urgent action centre, property/building selection, health states, map setup/floor links, audit activity/sync | Configured floor overview is a floor summary/link; no embedded mini-map |
| Property map | PGM/PNG + YAML import, origin yaw/resolution conversion, protected image, checkpoints, restricted/cleaning zones, docks, layers, pan/zoom/fit, selected details, blue planned/grey stored completed path styling | Genuine robot pose and travelled route depend on a future telemetry receiver; no live route claimed |
| Robots | Inventory registration, real-photo attachment, declared architecture, offline state, independent service placeholders and N/A measurements, mission history, capability-aware controls | Measured CPU/GPU/RAM/temp/network/battery/camera/depth/serial/AI/navigation, fault feed and equipment-maintenance log backend absent |
| Missions | Inspection/reinspection/scheduled intent, checkpoint/robot/priority/requester metadata, pending authorisation, event/details/cancellation, no physical approval/dispatch | Schedule is stored intent, not an executing scheduler; actual approval/mission progress requires authorised commissioning |
| Complaints | Search/status/category/floor/building filters, pagination, full detail/location/resident/apartment fields, protected photo preview, linked work order, timeline, resident updates/rejection; internal notes/deadlines via linked order | Existing duplicate-link backend retained; dedicated duplicate-link control is not included in the redesigned complaint dialog |
| AI inspections | Original-image presentation, validated supplied box overlays, review confirm/reject, source/model metadata, create/match/link work order; no guessed model class options | Production ingest/model registry and live model-supported class list pending Codex 1; no model accuracy claim |
| Work orders | Table/Kanban, search/filter/sort/pagination, assignment/reassignment, due/escalation dates, SLA display, repair instructions, private notes, completion updates, audit history, evidence upload/comparison | Technician self-service/technician-originated update transport absent; new updates explicitly say manager-on-behalf |
| Technicians | Availability, specialisation/contact profile restricted to manager, workload/overdue/current/history | No separate technician login/application or authenticated technician-submission workflow |
| Verification | Separate AI recommendation and ticket lifecycle; original/current evidence, slider, metadata, explicit manager final closure/reopen/manual review; backend rejects unsupported closure | Real camera-matched fresh evidence requires model/calibration integration; UI tests use explicit synthetic QA fixtures |
| Cleaning | Physically verified capability gate, disabled unsupported execution, configured zones/history, N/A measured coverage | No installed cleaning hardware assumed; measured coverage, execution, missed-checkpoint telemetry and genuine scheduling pending hardware |
| Resident directory | Resident/apartment search, building filter, membership state, complaint history, pending invitation records, backend account access enforcement | Invitation email/SMS delivery and acceptance absent; multi-property account changes require central administration. Resident app unchanged |
| Reports | Current-property/date/building/floor/category filtering, genuine stored counts, response/resolution/SLA/reopened/recurring/workload summaries, mission terminal-outcome rates, real PDF/CSV, N/A uptime and calculation explanations | Uptime requires genuine heartbeat history; exports focus on work orders and summary, not every on-screen aggregation |
| Settings | Eleven sections; existing policy/account-security/session backend reused, saved connection configuration with no I/O, private account controls, audit search/pagination | Automatic retention deletion/backups not implemented; connection configuration does not activate transport |
| Packaging | Full frontend/backend/migrations/adapter/simulator/contracts/start scripts; dependencies locked; no runtime secrets or reference-source dependency | First install requires pip/npm registry access; remote deployment/TLS/managed operations are outside current local release |

## Exact remaining backend work

1. Production service identity provisioning, deployed-model registry, supported-class/category validation, authenticated inspection-event admission and heartbeat receiver. The shared manifest is a schema, not a registry implementation.
2. Read-only physical telemetry/fault receiver with measured resource/voltage/inference fields and independently timestamped service health; travelled-pose storage and uptime computation.
3. Invitation delivery, expiring acceptance and apartment membership onboarding; current records stay `pending_delivery`.
4. Equipment service/maintenance logging, and technician-originated completion authentication/provenance if technician self-service is required.
5. Automated retention, managed backups/restoration, monitoring and remote deployment configuration.
6. Authorised physical mission transport and schedule execution only in a separate commissioned integration; this build must keep execution disabled.

## Hardware-dependent features

Live poses/heading, camera/depth capture, actual model detections, LiDAR/controller/navigation health, voltage/charge/charging, CPU/GPU/RAM/temperature/network/inference latency, real mission progress/faults/uptime, matched fresh verification and cleaning measurements require genuine supplied hardware/service data. None are generated by this manager.

## Required from Codex 1

Use `shared/contracts/MANAGER_CAMERA_HANDOFF.md` and `HARDWARE_INTEGRATION_CONTRACT.md`: deployed model version and true supported classes/mapping; actual sample capture/events with original-image boxes; orientations; clock/calibration/viewpoint/depth semantics; heartbeat/fault/latency schema; service URL/auth/TLS plan and retry/idempotency behavior. Do not send private credentials in shared documents.
