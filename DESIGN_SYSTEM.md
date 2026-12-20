# ReInspect ORBIT design system

Shared tokens/controls live in `shared/ui/base.css`. Manager composition is in `manager-app/src/style.css`, settings-specific rules in `settings-edition.css`, and resident composition in `resident-app/src/style.css`. Later component and responsive overrides remain part of the effective cascade.

| Token | Light | Dark |
| --- | --- | --- |
| Background | `#F3F4F6` | `#111315` |
| Surface | `#FFFFFF` | `#1B1E22` |
| Raised | `#F8F9FA` | `#25292E` |
| Text | `#111315` | `#F3F4F6` |
| Muted text | `#6B7280` | `#A6ADB7` |
| Border | `#E5E7EB` | `#383E46` |
| Accent / hover | `#F95700` / `#DC4A00` | `#F95700` / `#DC4A00` |

Plus Jakarta Sans is the primary font; JetBrains Mono identifies references/dates/technical values. Latin normal subsets at weights 400–700 are bundled in `shared/ui/fonts`, then emitted into each app's own Vite assets. Font contents, metadata and OFL notices are retained; no font CDN is required. Typical headings follow the original 30px page / 19px section / 16px subsection hierarchy with responsive adjustments.

Cards use 16px corners, 1px neutral borders and `0 4px 20px rgba(0,0,0,.04)`. Standard buttons are at least 44px high, with explicit compact contextual variants; fields/dropdown triggers generally use 48px. Icon stroke is 1.75px. Orange identifies primary actions/selection; semantic colors have readable status labels. Orange primary buttons use dark text for contrast.

The manager desktop shell has a 76px collapsed rail, expanded navigation and a scrollable navigation region. At 1023px and below it becomes a controlled drawer. Main spacing adapts at 1279px, 767px and 479px, with larger desktop rules at 1600px. Tables scroll inside dedicated wrappers; the document should not scroll horizontally. Resident content centers in a 540px mobile column on wide screens, with five equal bottom-nav items and safe-area spacing.

Portaled dropdowns avoid table/modal clipping and support keyboard selection, search when enabled, Escape and focus return. Tooltips explain icon-only controls. Shared dialogs provide title/close/focus/Escape behavior. Settings has tablist/tab/tabpanel semantics and Arrow/Home/End navigation. Closed mobile navigation is inert; reduced-motion rules remove nonessential transitions.

The map uses neutral fictional floor/room/wall layers, bright-blue planned route (`#168BFF`) and grey travelled route (`#9CA3AF`), without painted decorative grids or route arrows. Issue position and robot orientation convey separate records. Missing measurements use unavailable states.

These implementation rules are not a blanket accessibility certification. The final visual QA report records actual screenshot, keyboard, clipping, contrast and narrow-screen checks; shared CSS alone does not prove every state passed.
