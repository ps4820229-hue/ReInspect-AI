# Final end-to-end results

As of 2026-12-20T18:12:26.507223+05:30. PASS means the stated scope passed; BLOCKED means a required dependency is unavailable; NOT TESTED means the action was not executed. An existing interface alone is not a pass.

| Feature / workflow | Status | Actual evidence and limit |
| --- | --- | --- |
| Existing Ubuntu backend and disabled physical dispatch | PASS | Current health and read-only SQLite integrity check; existing process retained |
| Existing 19 private recovered maps | PASS | Operational record count preserved; no private map published or exported |
| Jetson host identity | PASS | Dedicated pinned ED25519 known-host entry matched; strict verification retained |
| Jetson SFTP authentication/package retrieval | BLOCKED | Available key rejected; local masked authentication did not establish access; exact remote ZIP not downloaded |
| 149package checksums | NOT TESTED | No package bytes available;149 is the supplied package claim, not a local count |
| Genuine occupancy/pose in Ubuntu | BLOCKED | 0 received occupancy records and 0 pose records; no hardware mapping display pass |
| A: resident complaint → review → worker repair → resident notice | PASS | Prior12-case resident/delivery/permission result retained; not rerun as a new result |
| B: AI evidence → explicit manager review → deduplicated ticket → resolution | PASS | Four new isolated backend tests; synthetic observations and photographs only |
| C: delivery request → loading → navigation-request workflow → receipt | PASS | Prior isolated mock-fleet application workflow; no physical dispatch/completion claim |
| D: qualified grid → saved draft → review/floor assignment → waypoints | PASS | Six new isolated backend tests; no real Jetson save/load/localization claim |
| Resident/Worker robot-control restriction | PASS |24 isolated HTTP 403 assertions plus actual LAN read/acquire denials retained |
| Major dashboard rendering and mobile layouts | PASS |94 current browser captures with0 JS/HTTP/overflow failures; earlier34 mapping and19 actual read-only control checks retained |
| Every possible button/dialog transition on all native platforms | NOT TESTED | Capture coverage is not exhaustive interaction or native execution acceptance |
| Physical Android / current Windows execution | NOT TESTED | Prior signed APK emulator evidence retained; actual handset debugging not available, Windows execution environment unavailable |
| Map geometry compared with actual ROS grid | BLOCKED | Actual handoff and stream unavailable; no geometry has been fabricated |
| Navigation, pose, planned path, trajectory and acknowledgments | BLOCKED | Do not infer real interfaces from the independent browser report |
| Physical movement / dispatch tests | NOT TESTED | Deliberately disabled; no commissioning or motor command performed |

The new focused B/D run passed 10 tests in 9.272 seconds, with no failures/errors/skips. Its exact cases and prior A/C evidence are in verification/final-jetson/workflow-B-D.json and WORKFLOW_B_D_STATUS.md. Counts overlap with previous suites and are not combined into a new full-regression claim. No product defect was found by those cases.

The updated release packages carry current evidence without declaring that blocked integration is complete. Android/Windows binaries remain byte-identical because the product clients did not change. Existing signing material and all operational records remain untouched. No external publication or competition submission was performed.
