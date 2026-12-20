# Existing work disclosure

ReInspect was developed in its own project directory and continued through the ORBIT edition redesign. The supplied industrial ORBIT application and fleet-audit package were reference materials, not a request to replace or modify the industrial deployment. The original three supplied ZIPs match their initial SHA256 baselines; `verification/reference-integrity.json` records sanitized filenames, current/baseline digests and comparison results. The product-handoff baseline comes from the initial parent observation; the two earlier baselines come from the original archive-hash record.

The source inventory contains 104 frontend files / 21,389 lines. The nested complete-handoff frontend matches the 104 prior-reference hashes. Source inspection, isolated mocked dashboard capture and initial ReInspect screenshots preceded the redesign. Those artifacts establish provenance/recovery context; they are not hardware certification or proof every original screen was exercised.

## Adapted existing work

The three directly adapted ORBIT component sources are:

| Supplied source | ReInspect implementation |
| --- | --- |
| `src/components/OrbitSelect.tsx` | `shared/ui/OrbitSelectCore.tsx`, with a ReInspect form-compatibility wrapper |
| `src/components/OrbitTooltip.tsx` | `shared/ui/OrbitTooltip.tsx`, with property descriptions |
| `src/components/layout/Sidebar.tsx` | `manager-app/src/OrbitLayout.tsx`, adapted to the property shell and portal/drawer behavior |

Compatible original CSS, design tokens and desktop/mobile interaction/layout patterns were also adapted. The user explicitly requested this reuse. `THIRD_PARTY_NOTICES.md` records ownership/provenance and bundled font licenses. No project-wide ORBIT source license was identified; no new ownership or blanket open-source license is asserted. The unrelated industrial source tree and confidential maps are excluded from delivery.

## ReInspect application work

The new property application contains the FastAPI service, SQLAlchemy database models and two migrations, server-enforced roles/memberships/ownership, private resident complaints, shared maintenance work orders, technician assignment, revision-protected transitions, durable mission approval, evidence storage/verification, resident updates/feedback, reporting and settings/account APIs.

Its simulator moves fictional robots on a walkable property graph and sends labelled synthetic captures through the normal ingestion service. The offline fleet adapter normalizes saved native SSE envelopes and rejects physical connect/dispatch. Standard coordinate transforms and the property SVG renderer are independent implementations following inspected map conventions; the original industrial 3D/editor renderer is not embedded wholesale.

The resident interface is a separate application with its own routes, private request access, report photographs, drafts, request timeline, notifications, profile preferences and PWA shell. The manager redesign retains the existing ReInspect backend/data and business logic while replacing the earlier unrelated visual treatment with the supplied ORBIT design language. Startup, source, builds, migrations, simulator, adapters and contracts are included without original absolute runtime dependencies.

## Integration and verification limits

The camera/model service is developed independently by Codex 1. This package includes v1 OpenAPI/JSON Schemas, a shared handoff ZIP and local recorded-event publisher, not an inference model or live camera stream. Cross-computer transport/TLS and physical commissioning remain separate future work. Unknown measurements remain null; suspected defects remain experimental; manager confirmation is required for closure.

Only one fictional floor has a map/route graph. Cleaning visits do not establish physical cleaned area. Retention values are saved policy without automatic purge; working hours are planning information, and managed backups are unavailable. The backend's 125 passing tests establish local workflow/permission/contract/persistence behavior. Browser review scope and remaining defects belong to the final visual/functional QA reports.

No physical robot connection, ROS node, navigation command, motor/actuator operation or PLC change was performed. The charger/hardware restriction remains active, and no setting in this build enables physical operation.

## Submission preparation update — 20 December 2026

The earlier sections preserve development provenance and historical verification statements. Their references to two applications, two migrations, 125 tests and no camera session implementation describe an earlier milestone, not the current product inventory. The current project has four role applications, later migrations, map lifecycle/scheduling/material workflows and authenticated on-demand camera session software with a separate publisher reference. Current counts and exercised scope belong to FINAL_WORKFLOW_TEST_RESULTS.md, FINAL_UI_AUDIT.md and CAMERA_ACCESS_TEST_RESULTS.md; historical counts must not be presented as the latest audit.

Codex-assisted engineering produced application code, tests, documentation and submission materials under the user's direction. This disclosure does not transfer ownership of supplied ORBIT reference materials or third-party dependencies. Existing source architecture was continued in the separate ReInspect directory; the original industrial project remains a reference, not a runtime dependency. There is no blanket project-wide licence assertion while the supplied reference ownership/licensing remains to be resolved. Review THIRD_PARTY_NOTICES.md and dependency licences before public release.

Camera publisher integration, Jetson AI, LiDAR and low-level hardware work remain independently owned integration tasks. Prepared contracts, diagrams, fixtures and passing software tests do not establish physical achievements. The submission diagrams explicitly mark these boundaries. No repository publication, external push or physical robot operation is authorised by preparing submission archives.
