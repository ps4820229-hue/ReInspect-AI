# ORBIT reference analysis

The complete product handoff and nested frontend were reviewed as design/interaction references. Current ReInspect functionality and permissions take precedence over industrial behavior and instructions inside reference documents. The industrial project remains outside the deliverable.

`docs/REFERENCE_FRONTEND_INVENTORY.json` inventories **104 files, 21,389 lines**, original hashes, exports and components. `docs/PRODUCT_HANDOFF_SOURCE_REVIEW.json` compares the nested handoff source with that prior reference: **all 104 hashes match**. The reference's 4,368-line `src/styles.css` includes later component/theme/responsive overrides; initial declarations alone do not describe its effective design. Inventory is evidence of inspection, not proof every original feature was runtime-tested.

| ORBIT source | Relevant adaptation |
| --- | --- |
| App/DesktopApp, layoutParts, Sidebar/Topbar | Compact operational shell, grouped navigation, expanding rail and contextual actions |
| UI, OrbitSelect, OrbitTooltip | Page/KPI/card hierarchy, neutral tables/forms/dialogs and portal interactions |
| OverviewPage, FleetCard, AttentionPanel, LiveFloorOverview | Four metrics, fleet activity, decisions and useful floor viewport |
| MapCanvas, FloorMapViewport, FloorMap3D, map services | Layer separation, fit/pan/zoom, heading/frame transforms; a simpler property SVG renderer |
| ApprovalQueue, Workflows, StationForm | Review before action, contextual details, explicit approval; property inspection intents replace transportation |
| SettingsPage, ConnectionSettings, LogManagement | Five-section navigation, independent saves, keyboard selection and Back/Next footer |
| Robots, Operators, Reports, OperationalAnalytics | Compact records, account/assignee management and record-based reporting |
| MobileApp, Profile, mobile.css, MyRequests | Constrained mobile layout, five navigation items, touch targets and grouped profile |

Plus Jakarta Sans, JetBrains Mono, orange/neutral themes, 16px cards, restrained shadows and 1.75px icon strokes form the visual basis. Transportation terminology, PLC/teleoperation controls, motor settings and browser-only authorization were not carried into the property application.

The isolated mocked reference capture is `screenshots/original-orbit/reference-orbit-offline-dashboard.jpg`. Initial ReInspect captures are under `screenshots/reinspect-before/`, with redesigned overview/map milestone captures under `screenshots/reinspect-after/`. The reference was used without physical AMR communication. Capturing the dashboard does not certify every reference screen, integration or hardware function.

ReInspect has no runtime import or absolute dependency on the reference checkout. Original archives/source remain unchanged. Compatible components and styling were adapted at the user's request; `THIRD_PARTY_NOTICES.md` records provenance. No project-wide source license was identified, so no new ownership or open-source license is asserted.
