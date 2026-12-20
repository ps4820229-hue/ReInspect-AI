# Final verified-interface handoff requirements

The current application preserves its existing authentication, property/robot/device bindings, camera permissions and frozen v1 contract files. No new publishing capability or motion permission was silently granted. Mapping and navigation actions cannot be activated from screenshots or an unverified topic-name guess.

Codex 1's source handoff remains remote under `reinspect-integration-v2/CODEX2_EXISTING_AMR_INTEGRATION.md`. The current pinned SFTP authentication is rejected. An updated integration ZIP is being prepared separately; no successful download, map-frame alignment or hardware dispatch is claimed.

Provide the genuine deployed ROS distribution and the exact available API/service/action interfaces, message schemas, topic/service names, endpoint authentication, supported lifecycle transitions, acknowledgment/error identities, frame graph, timestamp basis and measured clock uncertainty. Include samples of actual mapping occupancy data, navigation feedback/path, goal status and cancellation acknowledgments. Document whether map loading, map serialization/resume, initial-pose application, waypoint order/dwell and parking are supported. Previous Nav2 verification records are provenance, not current commissioning evidence.

Existing `MAPPING_INTEGRATION_CONTRACT.json` and `shared/contracts/mapping-integration-v2.schema.json` define inbound-only occupancy and pose transport. Named prepared sessions accept a genuine bounded grid; an administrator explicitly saves it as a new draft. Existing-map telemetry requires exact grid geometry and map revision. A qualified pose needs its own fresh transform proof. These routes do not issue SLAM or navigation commands. Do not reinterpret raw LiDAR as a map or robot position.

Navigation and patrol requests already pin a published map version and named destinations, heading, order, finite repetition and optional parking. Requests remain pending review, and no route, ETA, progress or physical completion is invented. Use the existing mission and delivery event contracts only when their actual correspondence to the verified Jetson adapter is documented. Do not invent a new callback format to make an end-to-end test pass.

The private recovered library contains 19 genuine unassigned maps. Their filenames do not establish which map belongs to the current Robotics Lab floor. An authorized operator must verify that association, create/edit the draft's legitimate stations and separately publish it before map-dependent planning. No private map, catalogue or actual floor screenshot belongs in the public integration/source package.

The reusable camera viewer reads the additive `GET /api/v2/camera/robots/{robot_id}/status` health/authorization projection. The original v1 status, publisher, evidence, session and signaling contracts remain unchanged. Hardware connected, viewing grant expired and publisher not ready are separate states. Renewal and physical privacy enforcement remain explicit requirements.

Physical movement remains disabled throughout software validation. Actual navigation and loading/unloading milestones require independently verified device/controller commissioning, emergency-stop/watchdog behavior, scoped operating authority and genuine identity-bound confirmations.
