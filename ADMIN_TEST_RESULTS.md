# Administrator test results

## Automated and integrated checks

The complete current backend suite passed **306 tests** in 176.89 seconds, including **37 administrator tests** and **3 simulator/map regression tests**. The only warning is an existing Starlette/AnyIO BlockingPortal deprecation. **36 JavaScript tests** passed, including all 7 supplied map-geometry reference tests. TypeScript and all four production frontend builds passed. Sanitized results are in `verification/admin/test-summary.json`.

The isolated integrated server on port8796 passed **57 HTTP/asset checks**: four role logins with independent bearer tokens, administrator authorization, correct property scope, deep routes/assets, map import/draft reload/publication, manager visibility/read-only guards, workflow validation, independent settings persistence, audit export and false physical-operation flags. These checks used generated synthetic maps and accounts only; see `verification/admin/http-acceptance.json`.

## Browser acceptance

**80 administrator layout cases passed**: eight destinations ×320/390/768/1366/1920 CSS-pixel widths ×light/dark themes. Every case records actual viewport dimensions, document width, typography and important-label ellipsis checks in `verification/admin/responsive-cases.json`. No horizontal page overflow, sub-12px checked text, sub-16px form input or important-label CSS ellipsis remained. Long English/Tamil map and station names use bundled fonts. The administrator interface itself is English; its saved language field is explicitly preference metadata, not a claim of a fully translated administrator UI.

Actual browser interactions passed: protected admin sign-in; PGM/YAML file selection/import; station/checkpoint placement; editing type/name/orientation; save and direct-link refresh; precise placement at200% **map-canvas** zoom; occupied and unknown-cell rejection; immutable publication; workflow save/validate from the published revision; settings unsaved-input preservation across an independent section save; arrow/End keyboard tab navigation and visible focus; cloning a published map and saving free corner cells(1,1) and(118,98). See `verification/admin/browser-workflow.json`.

Populated Overview, Equipment and Approvals controls all kept Pause/Dispatch disabled. A validated workflow also exposed a disabled Dispatch button. `verification/admin/physical-controls.json` records the actual browser control states. No robot driver, ROS, SLAM, serial, scan execution or physical command was used.

Visual inspection identified and corrected squeezed mobile settings tab titles and overlapping long map labels. Tabs now stack title and description; short map labels reference full names in the inspector/tooltips. Corrected Maps and Settings cases were rerun in both themes at all five sizes. Images are in `screenshots/admin/`, including desktop/mobile Maps, Overview, Settings and validated workflow captures.

## Preserved data and startup

Consistent copies of both pre-existing databases upgraded through migration0010 with all existing rows retained. The actual workspaces were privately backed up, upgraded and restarted without merging them. Existing primary28/development334 pre-upgrade rows remain, with explicit membership policy transitions for unverified newly created accounts; normal development simulator heartbeat/charging cache updates are distinguished from historical record changes. Eight role logins and ten application links passed across both services. See `verification/admin/live-upgrade.json`.

The administrator account is explicitly provisioned; no role is converted or self-elevated. The primary administrator URL is `http://127.0.0.1:8790/admin/`; manager is `/manager/`. The former `/admin/` response was verified as404 before deployment. Browser navigation to that missing response was blocked, so no screenshot of the404 response is claimed. `before-existing-manager.jpg` is a preserved earlier manager screenshot; the after images show the new administrator workspace.

## Limits recorded honestly

Native browser zoom at125/150/200% is **unverified**: the preview did not change viewport/DPR after Ctrl+0/Ctrl+plus. This differs from tested200% map-canvas zoom. OS-level mobile/tablet devices and assistive technology were not certified. Live mapping, physical localization/navigation, station commissioning, physical material transport and external email/SMS/camera services are outside these software results. Read-only schemas for future map/scan/pose providers are supplied; a live ingestion transport is not implemented.

Fresh-extraction setup and startup passed: new virtual environment, locked Python install, npm ci, four rebuilds, migration0010, separate clean bootstrap,32HTTP/asset/publication checks and41focused regressions. Results are recorded in `verification/admin/fresh-extraction.json` and `FINAL_MASTER_HANDOFF.md`. This document does not substitute a source inspection or an HTTP check for visual proof.
