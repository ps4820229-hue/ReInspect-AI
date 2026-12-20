# LiDAR on-demand viewing — software verification

20 December 2026. Existing project extended in place. No Arduino firmware, AI model, motor, navigation or hardware service was changed. Physical operation remains disabled. The independent Jetson publisher and existing SSH/TLS configuration are preserved.

## Implementation and root cause

The prior viewer recalculated its radius from the largest valid return on every packet: `ceil(max(valid_ranges) * 1.1 * 2) / 2`. Changes in the farthest observed return caused the 2.5 m / 4 m jumps. It also polled raw arrays on component mount. The replacement keeps radius in independent user-controlled state, starts at 5 m and never derives zoom from packet content. Equal SVG axes, a stationary origin and genuine polar coordinates are preserved; points outside the selected circle are clipped, not changed. Null/invalid values create no point or interpolated sector.

The idle card requests lightweight health only. It creates no viewer or raw request until an explicit click. Active views use an authenticated robot-scoped 30-second lease, renewed after 10 seconds, with a 600-second absolute maximum and earlier authentication/membership/grant expiry. A 1-second server cleanup task and per-request authorization enforce expiry independently of browser events. Publisher demand lasts at most 5 seconds and is independent of health telemetry/local acquisition.

## Verified so far

| Check | Result | Evidence |
| --- | --- | --- |
| Focused backend and existing sensor/migration checks | PASS |60 passed,0 failed/errors in58.30 seconds. Includes raw-off intake/read denial, unchanged health, multi-viewers, last-stop demand, expired lease and demand rejection, grant/membership/logout expiry, exact-login ownership, property/role restrictions, no stale pre-session packet replay, legacy-route bypass prevention and actual migration compatibility. |
| New LiDAR helper checks | PASS |7 passed: fixed radius/zoom, genuine coordinates, invalid returns, health/scan timestamp aging, raw-request eligibility and measured browser receipt rate. |
| All JavaScript helper tests | PASS |66 passed,0 failed. Existing camera helpers included. |
| TypeScript and all four production builds | PASS | All four built into private staged directories; active distribution not overwritten during compilation. |
| Focused real-browser fixture suite | PASS |30 checks: no raw/session on mount, radius stability, manual zoom/reset/presets, stationary/equal coordinates, diagnostics, fullscreen, responsive light/dark 390/768/1440, stale hiding, stop, hidden tab, network recovery, refresh/navigation/logout, renewal rejection, permission denial, camera never automatically opened. |
| Actual HTTP backend + browser + software publisher | PASS | Six checks in separate copied QA storage: zero raw requests with zero viewers; explicit lease→demand→ingestion→display; zoom survives new HTTP scans; last viewer stop ends browser raw reads and software publisher raw POSTs; lightweight health continues; camera never opened. Five genuine-to-the-test-fixture packets accepted; these are controlled software inputs, not Jetson hardware evidence. |
| Camera implementation compatibility | PASS | Existing camera backend contracts/modules and viewer hashes unchanged. Publisher reference suite 13 passed/1optional RTC skip in the default environment; isolated prior optional-RTC run passed 14. |
| All four dashboard regression routes | PASS | 318 cases over 40 routes, 3 widths, light/dark and resident/worker English/Tamil; no overflow or JavaScript errors. |
| Full backend regression | PASS | 618 passed, 0 failed/errors in 377.70 seconds, disposable storage. One third-party deprecation warning. |
| Active application deployment | PASS | Deployed `2026-12-20T05:00:39.886683+00:00`; one necessary backend restart, no migration. Accounts/property/equipment/bindings preserved; database integrity and existing TLS-CA validation passed. No SSH/proxy/credential/hardware-service change. |
| Updated active pages default-off behavior | PASS | Six requested admin/manager routes loaded in real Chromium with zero raw scan requests and zero implicit viewing-session creations. No page errors or overflow. Explicit Stop ended all owned raw requests. |
| New Jetson scans through on-demand integration | WAITING FOR PUBLISHER | An explicit administrator viewing attempt waited 15 seconds after deployment and received no new scan. No hardware-side zero-transmission claim or fresh visualisation claim is made. Codex 1 has the ready demand contract. |
| Zero raw outgoing Jetson payloads with no viewer | WAITING FOR CODEX1 | Server rejection is not proof of network silence. Independent publisher must implement and measure version 2.1 demand behavior. |

## Roles and preserved data

Scoped administrators may explicitly view. Managers require an explicit unexpired robot-scoped LiDAR grant; no manager grant was added automatically to the operational database. Residents/workers and integration accounts cannot use browser viewing routes. Existing integration identity/capability binding is reused for registration, demand and raw publishing. No new passwords, tokens or keys were generated for the active deployment.

Lease/grant/publisher state uses existing `management_records` kinds. No database schema migration is required, no old rows are deleted, and no map/pose is synthesized. Existing raw URL/body schemas remain, with the intentional additional active-viewer authorization precondition; camera, AI, health, localization and authentication interfaces are unchanged.

## Frequency and timestamp interpretation

The earlier 20-minute live window received 236 new health reports and3,084 raw packets. Hardware scan frequency was approximately 13.1–13.2 Hz; per-packet backend reception was typically 2.7–3.0 Hz. These describe separate stages. The browser now polls only during viewing and reports its own rate from distinct packets received. Re-reading the same packet does not increase that measured rate. No smoothing or scan interpolation is used.

Source timestamp basis/uncertainty, sequence, valid samples, sensor frame, capture/reception time and backend rate are in collapsed Diagnostics. Freshness uses server-relative ages plus a monotonic browser elapsed clock; unknown/stale timestamps hide previous points. LiDAR source clock uncertainty is publisher reported and is not an independent synchronization calibration or network-latency measurement.

## Test evidence

- `verification/lidar-on-demand/backend-focused.xml` (private raw report; portable result summary accompanies release).
- `verification/lidar-on-demand/browser-results.json`.
- `verification/lidar-on-demand/http-end-to-end.json`.
- `verification/lidar-on-demand/responsive-cases.json` (final run).
- `screenshots/lidar-on-demand/lidar-off.png` and `lidar-active-fixture.png` — visually inspected UI fixtures.
- `screenshots/lidar-on-demand/lidar-real-http-fixture.png` — actual HTTP software fixture, not physical Jetson scan evidence.

Private camera imagery/video was not captured. The pre-change physical-source screenshots remain dated historical evidence in `screenshots/live-integration/`; the newer controlled fixture captures verify UI behavior and must not be presented as new physical findings.
