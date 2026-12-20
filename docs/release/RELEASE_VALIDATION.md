# Current release validation — 20 December 2026

The final application-integration release supersedes the historical software counts below. See [current test results](../../FINAL_INTEGRATION_TEST_RESULTS.md), [integration report](../../FINAL_APPLICATION_INTEGRATION_REPORT.md) and verification/final-integration. Current results: 685 backend tests; 47 focused refactor checks plus four final status checks; 66 JavaScript tests; 13 publisher tests with one optional skip; 12 desktop tests plus four repeated profile checks; 318 responsive browser cases; 41 inbox/permission checks; five AI-review checks; 11 resident/worker checks. Focused counts overlap.

The existing application was deployed after backup, preserving accounts, the private 19-map library, integration bindings and grants. Camera legacy compatibility is restored with additive v2 status. The installed launcher can select the operator's existing private deployment profile; no actual profile is distributed. Genuine mapping/navigation service integration remains dependent on Codex 1's handoff. All physical dispatch remains disabled.

Exact final archive hashes and clean-extraction validation reports are distributed alongside the ZIP files. A historical report does not validate a newly rebuilt archive. Private floor-plan images, operational records, credentials, trust anchors and deployment configuration are excluded from public packages.

## Historical validation record

# Release validation — 20 December 2026

This is a local distribution record. No archive was published externally, no active Jetson SSH/TLS connection was reconfigured and no physical operation was enabled. Exact archive hashes are supplied as sibling `.sha256` files; a ZIP cannot contain its own final hash.

## Completed verification

| Check | Result and scope |
| --- | --- |
| Backend regression | 618 passed in isolated storage, 377.70 seconds, including the new LiDAR viewing changes. |
| JavaScript regression | 66 passed after the LiDAR viewing changes; 7 are new LiDAR helper checks. |
| Camera publisher | 13 passed / 1 optional skip without RTC dependencies; subsequent optional-RTC unittest run passed all 14, including software two-viewer loopback. These counts overlap. |
| Existing-record preservation | Six isolated upgrade tests passed. All rows in 49 legacy tables preserved across the reversible v2 migration round-trip; seven new tables exercised. No operational database was downgraded. |
| Four-application browser matrix | 318 cases passed over 40 routes: administrator 12, manager 15, resident 6, worker 7. Three widths, light/dark; resident/worker English/Tamil. No horizontal overflow, JavaScript errors or visible text controls below the test's 12px threshold. This is not an assertion that every possible interaction was manually exercised. |
| Live receiving-side monitoring | 236 new health reports and 3,084 raw packets during the 20-minute window. See ../../LIVE_INTEGRATION_ACCEPTANCE.md for exact measurements and blockers. |
| Desktop lifecycle/security | Eight tests passed; five browser cases passed. Real Debian-payload extraction installed pinned dependencies, started all four entry routes, preserved accounts/property across restart, tested single-instance behavior and shut down its own processes. Linux x86-64; no ARM64 installation claim. |
| Frozen compatibility checkpoint | 63 existing contract files and five authentication definitions unchanged. Additive versioned LiDAR viewing contracts are documented separately. |

The exact final ZIP extraction is verified after building the archive; its digest-bound report is distributed alongside the ZIP as `ReInspect-Final-GitHub-validation.json`. A local copy may also be saved at `verification/final-release/clean-final-extraction.json` after archive generation. Check that report for `passed:true` and matching archive SHA-256; it cannot be embedded with the hash of its own containing archive. The existing clean baseline installed/built/initialised/restarted all four applications in 57.97 seconds using disposable storage; its archive digest does not validate a later ZIP.

## On-demand LiDAR update

The version 2.1 implementation passed 60 focused backend checks, 30 browser fixture checks, 6 actual-HTTP/software-publisher checks and the full suite above. The active application was updated at 10:30:39 AM IST with one necessary backend restart. Database integrity, existing account/property/equipment/binding preservation and existing TLS-CA validation passed. No new migration, camera grant, credential, SSH/TLS configuration or hardware-service change was made. Raw LiDAR defaults off, and the 5 m viewing radius no longer rescales with incoming returns. See ../../LIDAR_UI_TEST_RESULTS.md.

## Current hardware limits

Camera acquisition and browser playback are separate measurements. Brief actual decoded browser playback, fullscreen and first/last-viewer lifecycle were observed, but selected global IPv6 media routing was outside the explicit approved network configuration. Publisher privacy qualification remained intermittent. No private camera image/video was saved. Actual redaction effectiveness, sustained stream reliability and the 15 FPS target remain unaccepted.

No genuine AI observation/evidence event arrived during the live window. No model precision/recall, calibrated map/pose, navigation, payload, endurance, emergency-stop certification or field business outcome is claimed. New on-demand LiDAR software can enforce receiving-side leases but cannot establish zero outgoing Jetson raw bytes until the independent publisher honors demand and that behavior is measured.

## Packaging boundaries

Public source export retains complete runnable frontends/backend/migrations, integration interfaces, simulator, portable startup/dependency files and existing-work disclosure. Private runtime databases, environment files, credentials, encrypted credential bundles, private keys, deployment trust/known_hosts, operator activation files, dependency caches and temporary logs are excluded. Actual connection configuration remains operator-owned. A manifest records every selected file's digest.

The original industrial reference archive and the active property deployment remain unchanged by package installation tests. Update testing covers the recorded migration/restart scenarios; operators should retain backups and review future migrations rather than treating a test as a universal recovery guarantee.

See the [capability matrix](CAPABILITY_AND_ACCEPTANCE_MATRIX.md), [technical documentation](TECHNICAL_DOCUMENTATION.md), `verification/final-release/`, `desktop/README.md` and the current focused LiDAR report.
