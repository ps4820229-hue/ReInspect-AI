# Technical questions and answers

**What runs in this release?** Four browser applications share a FastAPI service, database migrations, private evidence storage and property workflows. The source also includes simulator, adapters and versioned integration interfaces. Refer to the release validation for the exact packaged build.

**Where is the AI model?** Codex 1 develops the Jetson service independently. This application receives authorised observations and evidence and provides review workflows. It does not include a trained defect model or assert model accuracy.

**Is a recorded AI observation a confirmed defect?** No. Passive v2 observations enter a manager review queue. The event itself does not change a maintenance ticket or command the robot.

**Can the application repair a fault?** Workers perform repairs. The application coordinates reporting, work, evidence and review. It does not claim autonomous repair.

**Does opening a dashboard stream video?** No. An explicitly authorised administrator or manager must request viewing. The policy, grant, current session and publisher state are checked. Residents and workers are denied by the backend.

**What happens when the viewer closes or loses its network?** Browser cleanup, server expiry and the publisher’s bounded lease provide independent stop paths. The last viewer removes video demand. Local AI inference has a separate lifecycle. Actual Jetson compliance needs hardware acceptance.

**How is stale video handled?** The viewer checks decoded frame freshness and valid frame metadata. Stalled imagery is removed from the live presentation. Frame overlays require exact association; latency is unavailable when it cannot be measured reliably.

**Is audio recorded?** The camera design is video-only. It introduces no microphone capture or continuous video recording. Authorised still-image evidence is a separate operation.

**Does a raw LiDAR plot prove localization?** No. Raw scans use the named sensor frame. A received localization report remains an attributed report; it does not establish independently commissioned transforms or update the robot’s operational pose.

**Can a schedule dispatch the robot?** Scheduling creates bounded reviewable requests. Stored approvals, telemetry, maps and login roles do not bypass physical commissioning or fleet authority.

**What protects existing accounts and data?** Changes use the existing authentication and migration system. Recorded upgrade checks preserved all old-table rows, and v2 additions have isolated downgrade/re-upgrade tests. Operators still need a consistent backup and deployment-specific recovery validation.

**Is this ready for multi-host deployment?** The supported arrangement is currently one backend host with SQLite and configured private storage. Property scoping is implemented, but distributed reliability and production capacity remain unbenchmarked.

**What hardware results are available?** This submission makes no camera FPS, model accuracy, navigation, payload or battery measurement claim. The v2 software verification report identifies outstanding physical acceptance. Codex 1’s latest connection state must be obtained from that workstream.

**What existing work was reused?** Selected ORBIT interface components and visual patterns informed this separate application. The disclosure names those components and the remaining ownership review. Original industrial source and private maps are excluded from the distribution.

**Was AI assistance used?** Yes. Codex assisted with engineering, tests and documentation under the user’s direction. That assistance does not change the ownership of supplied material or establish physical results.

**What is the commercial evidence?** A property subscription and optional services are proposed. Customers, revenue, cost savings and service improvements remain to be validated.

**What is the main remaining technical risk?** Trustworthy private hardware input under clock, privacy, bandwidth and network-failure conditions. Independent commissioning and realistic field evaluation are needed before operational claims.
