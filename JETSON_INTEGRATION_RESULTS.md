> Public export: addresses in this historical document are documentation examples, not connection configuration. Consult docs/release/RELEASE_VALIDATION.md for this release.

# Jetson integration results

Checked 2026-12-20T18:12:26.507223+05:30.

| Check | Status | Evidence |
| --- | --- | --- |
| Strict host verification | PASS | Dedicated previously trusted ED25519 pin; SHA256:ddQP7pSVL4HIlVvlnsV9Wm4OeX89tlGMlwbITdFtbko |
| Existing key authentication | BLOCKED | SSH returned Permission denied(publickey,password) |
| Local masked authentication | BLOCKED | Did not establish an authenticated session; no password saved or requested in chat |
| Handoff download/internal manifests | BLOCKED / NOT TESTED | Exact remote JETSON_MAPPING_NAVIGATION_HANDOFF.zip unavailable locally |
| Local receiver preparation | PASS | Existing registered physical AMR has a matching prepared receiver and scoped mapping_telemetry binding; original expiry retained |
| Actual occupancy and pose reception | BLOCKED | No operational grid or pose records received at this check |
| Existing industrial/property data | PASS |19 private recovered maps retained; DB integrity passed; no fixture inserted in operational storage |
| Actual SLAM service/geometry/TF/navigation contract | NOT TESTED | Cannot read handoff yet; endpoints/messages not invented |
| Jetson hardware services and active SLAM | PASS(preservation scope) | No remote hardware/service/start/stop command sent; active mapping session not interrupted |

The user reports Jetson bridge connected, live SLAM,52 × 66 cells at 0.05 m/cell, pose,428 overlay points and capture-time TF. These are supplied observations; they are not an independent Ubuntu integration result. They cannot be substituted for captured packets or a verified handoff.

Requested remote file: bit@192.0.2.55:[operator-local-path] Requested local directory: JETSON-FINAL-INTEGRATION beside the application. RETRIEVAL_STATUS.json records the actual attempt. The former password-authenticated temporary session is no longer open; a masked prompt was attempted without saving credentials. Forwarding-only tunnel access was not repurposed for SFTP, and no access restriction was changed.

Next dependency: restore an authorized authenticated bit file-transfer connection or make the existing genuine package available through an authorized local transfer. No manual re-upload is requested by this report. Once available: validate every archive path and manifest; read all contract documentation; attach to the existing SLAM session; compare grid values/dimensions/resolution/origin/yaw and capture-time TF; verify fresh pose/scan/trajectory; test receiver disconnection without starting a second SLAM process. Do not execute navigation or motor operations while physical commissioning remains unconfirmed.
