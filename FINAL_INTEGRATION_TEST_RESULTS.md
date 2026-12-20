# Final integration verification — 20 December 2026

All software fixtures use disposable storage with physical dispatch and live command transport disabled. Operational read-only checks are separate. Counts below overlap where a focused suite repeats regression tests; they must not be added as independent coverage.

| Verification | Result | Scope |
| --- | --- | --- |
| Full application regression | 685 passed | Backend workflows, role permissions, integration ingestion, scheduling, mapping and private library. |
| Versioned camera refactor | 47 passed; final four status tests passed again | The full suite began before the refactor; this additional run verifies restored legacy behavior, versioned status and private packaging. |
| JavaScript | 66 passed | Shared state, including on-demand LiDAR helpers. |
| Reference camera publisher | 13 passed, one optional media test skipped | No hardware camera opened; no sustained browser streaming qualification claimed. |
| Desktop unit/lifecycle suite | 12 passed; four profile checks repeated after the startup guard | Independent storage, launcher ownership, startup, shutdown and single-instance behavior. |
| Existing deployment launcher | Passed | Adopts existing backend/TLS; closing the launcher preserves those processes, accounts, permissions and 19 maps. |
| Automatic deployment startup | Passed in separate storage | Starts a stopped configured workspace, all four applications, second-instance handling, restart/account preservation and clean shutdown. |
| Four frontend typechecks/builds | Passed | Administrator, manager, resident and worker. |
| Browser visual/responsive matrix | 318 passed, zero errors | 40 routes, 1440/768/390px, light/dark, resident/worker English/Tamil. |
| Inbox, camera permissions and reconnection | 41 passed | Browser actions in isolated storage, including explicit grant/renew/revoke and evidence separation. Operational grants untouched. |
| AI review to maintenance | Five passed | Notification opens source; human attestations required; durable ticket association and work-order link. Plain gray image is a labelled fixture. |
| Mobile resident/worker actions | 11 passed | Resident sorting; task acceptance/start, before evidence, supplies, hold/resume, after evidence, submission for independent verification and refresh persistence. |
| Frozen compatibility checkpoint | 63 files and five authentication definitions unchanged | Camera health extension is GET /api/v2/camera/robots/{robot_id}/status; existing endpoints remain intact. |

The UI fixture initially referenced an inactive checkpoint. Selecting a current shared checkpoint corrected the fixture; the application's refusal to select an inactive location was preserved. The worker fixture explicitly restored availability through its normal API before assignment. Neither action touched genuine records.

## Actual deployment and private map validation

The tested backend and all four frontend candidates are deployed to the existing port 8790 service after a private rollback backup. Protected database hashes, integrity and foreign keys are checked before/after; schema remains c126d2000015, with no new migration. Existing TLS CA verification passes. SSH/tunnel/hardware services, credentials and camera grants are unchanged. Physical dispatch and live command transport remain disabled.

All 40 genuine library checks and 25 checks across the four running dashboards passed without browser JavaScript or HTTP errors. Actual browser reports are held under private runtime storage because they include genuine floor-plan previews. A sanitized summary is distributed in verification/final-integration. It reports the exact completed checks without exporting floor-plan pixels, coordinates, names or metadata. All 19 assets remain private, unassigned and unpublished; zero published map versions is compatible with a 19-map private library.

## Release reproducibility

The exact final source archive is independently extracted, dependencies installed, four frontends rebuilt and the application initialized/started/restarted with isolated storage by scripts/verify-final-release.py. Its digest-bound result is supplied beside the archive as ReInspect-Final-GitHub-validation.json. Desktop payload validation is supplied alongside the desktop archive. Read those external reports and match archive digests: an archive cannot contain a report with its own final digest.

## Acceptance limits

A visible-control inventory and responsive matrix are not proof that every possible input combination or hardware transition has been exercised. Genuine SLAM lifecycle, loading, measured pose/heading/path, mission progress/cancellation and obstacle messages require Codex 1's actual service definitions. SFTP authentication currently prevents reading the identified remote handoff; no invented interface or progress substitutes for it. No renewed privacy approval, map-to-floor calibration, payload limit, physical transport, genuine AI defect, model accuracy or commissioning achievement is asserted by these software tests.
