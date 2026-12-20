# Existing frontend inspection and reuse

All 104 files in the supplied `src/` tree (21,389 lines) were inventoried, read by the inspection pass and hashed. `REFERENCE_FRONTEND_INVENTORY.json` records every file, exported interface/component, size and original SHA256. Focused review examined the map viewport, chassis visualization, map geometry, route direction/progress, approval queue, local storage/execution, navigation layout, UI dialogs, authentication and network interfaces. This inventory is evidence of source inspection, not a claim that all original behavior was runtime-tested.

| Existing source / pattern | ReInspect application |
| --- | --- |
| mapGeometry/mapVisualization origin, yaw and inverted image Y | `shared/ui/mapGeometry.ts`, `backend/app/geometry.py`: standard SE(2) projection and inverse, used by the SVG property viewport |
| routeProgress split traveled / upcoming | `splitRoute` renders traveled gray vs upcoming bright blue without changing the mission route |
| FloorMapViewport layers, fit, pan, zoom, selection, map-scoped objects | `manager-app/src/PropertyMap.tsx`: purpose-built property SVG renderer with the same viewport/layer separation, adding resident issues and cleaning zones |
| FleetCard / RobotVisual top-view chassis, wheels, lidar, heading | `shared/ui/RobotVisual.tsx`: a smaller property-themed chassis adaptation; hardware shape is illustrative |
| Sidebar / Topbar / UI dialog / badge / empty / timeline structure | `shared/ui/components.tsx`, manager shell and CSS: same reusable presentation patterns, new property navigation and accessible dialogs |
| ApprovalQueuePage / MissionActions / workflow publication gating | Explicit durable mission intent, separate manager approval, timeline, cancellation; no transport graph or PLC blocks exposed |
| localWorkspace and browser timers | Replaced with backend transactions, migrations and durable simulation; not suitable for private multi-user resident data |
| AdminGate client digest and mobile pairing | Replaced with server authentication, property membership and ownership checks |
| TeleopPanel, RobotControls, industrial editor/map editing | Excluded. They provide powers and industrial assumptions outside this property's scope |

The industrial UI is preserved separately. The current ORBIT edition additionally adapts supplied select, tooltip and sidebar implementations and compatible styling at the user's request; see `UI_COMPONENT_REUSE.md` and `THIRD_PARTY_NOTICES.md`. No confidential map or complete industrial source tree is redistributed. No runtime import references the reference checkout. Original source remains unchanged; reference dependency installation/runtime review occur only in the extracted review copy outside the deliverable.
