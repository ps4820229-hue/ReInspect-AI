# Typography and layout refinement

Updated 19 December 2026. This report records the source refinement and static checks completed for the final software audit. Browser acceptance results must be recorded separately from these source checks.

## Shared type system

Plus Jakarta Sans remains the primary interface font. Existing Tamil font assets and fallback fonts are retained. ORBIT colours, icons, page headings and primary metric sizes are preserved. No CSS zoom or transform scaling was introduced for typography. Existing map panning and anchored overlays retain their functional transforms.

| Shared token | Size | Purpose |
|---|---:|---|
| `--type-meta` | 12 px | Timestamps, identifiers, sidebar groups, compact metadata |
| `--type-status` | 12 px | Equipment state and workflow badges |
| `--type-secondary` | 13 px | Secondary descriptions and profile details |
| `--type-label` | 14 px | Form labels, actions and tabs |
| `--type-table` | 14 px | Table values |
| `--type-body` | 14 px | Desktop interface text |
| `--type-mobile-body` | 15 px | Resident and worker narrative content |
| `--type-input` | 16 px | Input, text area and dropdown values |

These tokens are defined in `shared/ui/base.css` and applied by role-specific selectors. They do not enlarge the root application or already-readable headings. All literal CSS font-size declarations below 12 px in the eight inspected stylesheets were replaced with the metadata role.

## Component refinements

- Manager sidebar: section labels and account details use readable text; expanded navigation and long property/account names wrap. Navigation rows use content height with minimum touch targets.
- Manager shell: topbar and property controls can wrap; narrow property filters stack; breadcrumbs, connection indicators and footer text use flexible heights.
- Cards and KPIs: labels wrap independently from unchanged large metric values. Flex/grid text children have `min-width: 0`.
- Tables: values use 14 px and wrap inside their existing horizontal scrollports. Status badges and actions allow multiple lines. Essential descriptions no longer use line clamping or ellipsis.
- Forms and dropdowns: form labels use 14 px and input values use 16 px. The shared ORBIT dropdown displays full multiline selections and options. Native HTML selects remain native; long option display therefore needs browser review and the options remain accessible when opened.
- Dialogs and settings: titles, long labels, read-only values and action groups have flexible wrapping. Existing scroll containment and minimum targets remain intact.
- Resident and worker: narrative request/update/notification text uses 15 px; secondary metadata uses 13 px; status and navigation metadata remain at least 12 px. Inputs use 16 px. Bottom navigation uses flexible link heights with increased content clearance. Tamil and long names can wrap.
- Worker task filters: wrapping tabs keep minimum touch heights; long labels and metadata can grow. Unavailable evidence labels use readable type and content-sized thumbnail containers.

Files changed: `shared/ui/base.css`; `manager-app/src/production-manager.css`, `style.css`, `settings-edition.css`, `tables-edition.css`; `resident-app/src/style.css`; `worker-app/src/style.css`. The unchanged map stylesheet was included in parsing checks.

## Verification completed

| Check | Result |
|---|---|
| PostCSS parsing of all eight applicable CSS files | Passed |
| Literal CSS font-size declarations below 12 px | Zero after changes |
| Font-size declarations scanned | 511 in the final source scan |
| `npm run typecheck` | Passed, exit 0 |
| Static active-manager JSX control scan | 140 button elements across eight active modules: 117 with explicit click handlers; 23 inside forms; zero without a click handler or enclosing form |
| Inline TSX `fontSize` / CSS literal sizes below 12 px in inspected frontend directories | No matching literal declarations found |

A handler being present does **not** establish correct business logic, persistence, permissions, error handling or successful browser interaction.

## Manager page source review

| Page | Source controls inspected | Findings requiring integration/browser verification |
|---|---|---|
| Operations overview | KPI links, action rows, setup and map links | Fleet-health display uses fixed explanatory strings in addition to service status. Verify final telemetry-connected rendering. |
| Property map | Floor, import files, checkpoint/zone/dock forms, zoom/fit/pan, layer switches, locations and inspection planning | Inputs are wired to authenticated APIs. Long location names and native dropdowns require browser inspection. No physical controls were invoked. |
| Robot equipment | Register toggle, equipment selection, photo upload, registration form and mission history | Display freshness/service telemetry needs integration review. Hardware declarations are labelled separately from observed telemetry. |
| Missions | New request, status filter, details, cancellation with reason | No start/physical-dispatch control. Source list does not apply the shell building selector. |
| Resident complaints | Search, status/category/floor filters, review modal, notify/reject actions and conversation | Legacy review endpoint remains wired in complaint detail; verify eligibility against the newer resident request lifecycle. |
| AI inspections | Review-state filter, overlay checkbox, evidence review, accept/dismiss/link actions | Unconditional disconnected notice must reflect final service health; shell building selector is not applied in the inspected source list. |
| Work orders | Search/status/priority/source filters, sort, table/kanban, details, assignments, deadlines, notes and repair evidence | All controls have handlers or form submission. Browser flow must verify current lifecycle transitions and submission errors. |
| Reinspection and verification | Compare evidence, comparison slider, manager decision actions and ticket navigation | Awaiting decisions applies building filtering; verification history did not apply the shell building selector in the inspected source. |
| Cleaning | Capability-gated scheduling, zones and stored history | Genuine hardware gating is intentional. Source zone/history lists do not apply the shell building selector. |
| Residents | Directory, invitations, contact attestation, approval/rejection/deactivation, history, community and messages | Separate forms and action handlers exist. Single-use, expiry and approval enforcement require API/browser tests. |
| Workers and technicians | Directory, invitations, approvals, profiles, materials/support, progress, updates and history | Mark-as-read action in the inspected source had no local error handling; check final implementation and failure state. |
| Reports | Date/floor/category filters, CSV/PDF downloads and metric detail | API error display exists. Date ranges, exports, pending states and empty values require browser/API verification. |
| Settings | Eleven section tabs, property/building/floor/policy/contact/security/retention forms | Explicit forms and handlers exist. Every persisted setting and permission remains part of acceptance testing. |

These findings were sent to the coordinating audit task for integration fixes; they are not a claim that the issues remain in the final implementation.

## Browser acceptance status

The required desktop/mobile/tablet, 100–200% browser zoom, light/dark and long Tamil text matrix is **not established by this source-only refinement pass**. The coordinating task must record actual browser case counts, screenshot paths, overflow/clipping/overlap results, and any unresolved issues before classifying visual acceptance as tested. Earlier screenshots and earlier edition tests do not validate these new typography changes.


## Final measured acceptance superseding the source-only status above

The coordinated final audit retained392manager and280resident page/size/theme/language cases and completed392worker cases. The administrator extension adds80cases(8pages×5widths×2themes), with actual viewport dimensions in verification/admin/responsive-cases.json. Checked visible labels/status/table text have no sub12px font, administrator inputs are16px, and important heading/status/definition ellipsis checks are empty. No page-level horizontal overflow remained. Local Noto Sans Tamil assets support long Tamil names; manager/resident/worker visual and language checks remain distinct from the English administrator UI.

Browser source findings were resolved where applicable: manager fleet-health and camera/AI notices reflect received telemetry; mission/inspection/cleaning/history building filters are applied; complaint lifecycle guards and worker inbox error handling were corrected. Original source-only findings above record the review stage, not current unresolved status.

Actual visual inspection corrected mobile administrator tab title/description squeezing and long map label overlap. Full names remain in the wrapping inspector and accessible labels; compact C/S map IDs identify annotations. Selected corrected desktop/mobile light/dark images were inspected, and Maps/Settings cases reran after correction. Screenshots and browser-workflow evidence are in screenshots/admin and verification/admin.

Native125/150/200% browser chrome zoom is unverified because the preview did not apply keyboard zoom; this was not replaced by CSS scaling.200%map-canvas zoom was exercised with exact image-cell placement. PhysicalOSkeyboard/radio/PWA installation checks remain manual. Counts do not imply exhaustive fault-injection of every control.

## Ecosystem responsive extension —20December2026

No global enlargement was applied. New controls use existing role typography and layouts; mobile fields remain16px. Long operator/equipment identities and selected workflow locations are also displayed as wrapping supporting text. Administrator navigation now scrolls vertically to retain access to the added configuration/control/inbox pages on short screens. Apartment-completion copy is bilingual and wraps in its own card.

The latest312case matrix covers all active administrator/manager routes and resident/worker views at320,768and1366CSS pixels in light/dark, plus both English/Tamil for resident/worker. Every recorded case had no document overflow and no visible form field below16px; no error alerts were rendered. Save Map, transportation and independent supplies dialogs were visually inspected. Native browser zoom remains unverified, as distinct from viewport resizing or map-canvas zoom. See verification/ecosystem/responsive-cases.json and screenshots/ecosystem.
