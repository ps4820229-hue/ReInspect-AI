# UI component reuse

ReInspect continues its existing application and server workflows. The supplied ORBIT source is reused selectively; the unrelated industrial application is not a runtime dependency.

| ReInspect implementation | Source / reuse decision |
| --- | --- |
| `shared/ui/OrbitSelectCore.tsx` | Adapted original OrbitSelect: portaled positioning, keyboard selection, optional search and disabled options |
| `shared/ui/OrbitSelect.tsx` | Compatibility facade connecting existing controlled form handlers to the adapted select |
| `shared/ui/OrbitTooltip.tsx` | Adapted original tooltip with property-specific descriptions and unclipped portal placement |
| `manager-app/src/OrbitLayout.tsx` | Adapted Sidebar expansion/focus behavior; inert closed mobile drawer and refined outside-pointer/portal handling |
| Shared/manager CSS | Original tokens, component proportions, light/dark surfaces, controls and table styling |
| `OverviewEdition.tsx` | Original Overview/PageHead/Kpi/Fleet/Attention composition with real property records/actions |
| `PropertyMap.tsx`, `shared/ui/mapGeometry.ts` | Independent property SVG renderer following viewport/layer/frame conventions |
| `shared/ui/RobotVisual.tsx` | Compact top-down illustrative chassis adaptation; no hardware-shape certification |
| `SettingsEdition.tsx` and settings CSS | Original five-step navigation connected to additive persisted APIs |
| Resident main/style | Original mobile shell/Profile/MyRequests patterns around existing resident logic |
| `shared/ui/components.tsx` | Shared modal/evidence/badge/empty/loading/error/timeline patterns |

The three directly adapted component implementations are the select core, tooltip and sidebar. The wrapper and page/style adaptations are additional integration work, not claims that every page was copied unchanged. Preserve `THIRD_PARTY_NOTICES.md` and relevant source comments.

Map geometry independently implements standard origin rotation/screen-Y inversion, inverse transforms and route splitting. The renderer uses fictional geometry and backend records; it does not ship the full industrial 3D/editor implementation or confidential maps. Planned routes are bright blue and travelled routes grey; robot and issue markers remain separate.

Existing authentication, API calls, database data, complaint links, revision checks, mission approval, simulator ingestion and WebSocket subscriptions remain connected. Client-only industrial access assumptions were unsuitable for private resident records; server role/property membership remains authoritative. No joystick, PLC or actuator component was reused.
