# Visual QA — ORBIT edition

Executed locally on 19 December 2026 against the built, running applications. Screenshots are actual browser captures. No physical robot or camera connection was used.

## Three passes

1. **Reference and composition:** inspected the supplied ORBIT source, captured its isolated offline dashboard, then reviewed the redesigned sidebar/topbar, overview, floor map and all 13 manager routes in both themes at 1536 × 864. Original and before-redesign captures are preserved separately.
2. **Responsive matrix:** visited every manager route (13) and resident route (5) in both light and dark themes at all seven sizes below. This produced **252 distinct page/theme/size combinations**: 182 manager and 70 resident. Measurements and raw captures were retained. Final checks found **zero page-level horizontal overflow failures**. Wide data tables scroll inside their cards.
3. **Interaction and regression:** completed the resident-to-manager inspection/repair/reinspection/closure workflow, compared original/current captures and slider, checked table search/sorting, map context and checkpoint planning, all five settings sections, mobile drawer navigation/Escape, resident feedback and cleared drafts. Reviewed desktop/dark and mobile screenshot contact sheets. The live route boundary was adjusted to follow current robot pose rather than a slower mission snapshot.

| Requested CSS viewport | Themes | Applications/routes |
|---|---|---|
| 1920 × 1080 | Light, dark | All 18 routes |
| 1536 × 864 | Light, dark | All 18 routes |
| 1366 × 768 | Light, dark | All 18 routes |
| 1280 × 720 | Light, dark | All 18 routes |
| 768 × 1024 | Light, dark | All 18 routes |
| 390 × 844 | Light, dark | All 18 routes |
| 360 × 800 | Light, dark | All 18 routes |

The host browser used 90% zoom. Viewport overrides were calibrated against the page's measured `innerWidth`/`innerHeight`; the recorded CSS dimensions match every requested size. Raw screenshot pixel dimensions can therefore differ from the CSS viewport. No screenshots were retouched to conceal defects.

## Corrections found during QA

- Confined complaints/work-order table overflow at tablet widths; rechecked both affected light-theme pages at 768 × 1024.
- Migrated old resident drafts and bound submission keys to payloads. Identical retries reuse their key and uploaded photo reference; edits use a fresh key. Successful submission does not recreate the draft.
- Moved map selections to a contextual panel beside the map; mobile stacks the context below it.
- Removed decorative cleaning coverage bars. Only stored checkpoint visits are presented as measured simulation activity.
- Bundled fonts separately for both apps; removed absolute manager-font dependencies.
- Split report charts into a lazy module, eliminating the build's oversized-chunk warning.
- Distinguished unavailable status from available in badges and retained final manager confirmation after closure.

## Evidence

- `verification/browser-layout-results.json`: raw checks, including the historical failures and successful regression rechecks.
- `verification/visual-qa-summary.json`: final deduplicated 252-combination summary.
- `verification/browser-workflow-results.json`: completed workflow milestones.
- `verification/browser-console-results.json`: no captured browser errors or warnings in this run.
- `screenshots/original-orbit/`, `screenshots/reinspect-before/`: reference and preserved earlier stages.
- `screenshots/manager/`, `screenshots/resident/`, `screenshots/mobile/`, `screenshots/dark-mode/`: working page captures, filters, settings and verification states.

This is a browser/layout and workflow review, not a formal WCAG certification, physical-device test, load test or validation of an AI model. Long lists, operational tables and the extended sidebar intentionally have their own scrolling areas. Map pan/zoom supports small screens. The resident companion uses a centered mobile layout on desktop.
