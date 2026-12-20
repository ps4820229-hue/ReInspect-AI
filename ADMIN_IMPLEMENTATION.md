# Administrator workspace implementation

The existing project now serves an administrator application at `/admin/` and `/admin/maps`, from the same backend origin as the manager, resident and worker applications. The primary local origin is `http://127.0.0.1:8790`. This supersedes the earlier audit finding that administrator access was missing.

## Authentication and data scope

The administrator is a separate server-enforced `admin` role. Login validates the requested application before creating a session. Browser tokens use a separate `reinspect-admin-token` sessionStorage key; cookies from another role do not sign in the administrator app. Every administrator API uses the administrator dependency and active property memberships. There is no public administrator signup, role switch or automatic privilege conversion. Explicit local provisioning is documented in README and `scripts/provision-admin.py`.

An administrator with several properties may select an assigned property. Workspace rows, statistics and report exports use that scope. The directory lists roles and property memberships without exposing password hashes or private authentication tokens. Access approval for residents/workers remains in the existing manager workflow.

## Maps, stations and publication

The main map editor uses a 2D occupancy canvas and collapsible inspector. Mapping execution, map editing and localization occupy separate tabs. There is no invented live scan, pose, mapping readiness or operational 3D renderer. Missing hardware data remains unavailable.

The administrator can create a building/floor, upload a PGM/YAML pair, place stations and checkpoints in known free cells, change their image cell, name, type and world orientation, save/reload a draft, publish it, and clone an immutable version into a new draft. The source image and annotations are separate. Map zoom converts cursor positions using the actual image bounds; world projection reuses the existing shared transform. Orientation is counterclockwise radians in the map frame, presented in degrees in the inspector.

The importer accepts P2/P5 grayscale PGM (including supported 16-bit samples), up to 8 MB and one million cells; YAML is limited to 16 KB. It checks finite resolution/origin/yaw, negate, ordered thresholds, dimensions, exact uploaded filename and supported trinary mode. Paths, duplicate keys, aliases, unsupported metadata/formats, malformed samples and conflicting dimensions are rejected. It never resolves the YAML image reference. Unknown cells and walls cannot hold valid stations.

Published versions have unique immutable revision IDs and optimistic record revisions. Publication compares the expected current floor map and revision, preventing stale drafts from replacing a newer publication. Queued/running floor missions block publication. Prior checkpoint coordinates and mission map/route references remain intact; new points receive new checkpoint IDs, and retired shared points become inactive. Unversioned cached robot coordinates are cleared without rewriting historical telemetry or battery/timestamp values. The fixed fixture simulator does not navigate imported property maps.

Managers see the current published map and active points for their property. Legacy manager geometry endpoints reject changes on administrator-published floors, including checkpoint reactivation. Existing manager map tools continue to work on legacy floors. Unversioned zone overlays are suppressed on administrator-published maps; mission routes require matching map/revision. No publication sends a goal or device command.

## Workflow and settings

Workflow drafts select an exact floor/map/revision and ordered published station IDs. Saving and validating are separate actions. Validation checks current publication, property/floor, active point identity and duplicate checkpoints. A later publication invalidates old workflow eligibility. Validation creates no mission and dispatch remains disabled.

Settings retain the five handoff groups: Connection, Workspace, Security, Fleet defaults and Log retention. Each group has its own versioned save. The UI retains unsaved input while switching sections; tabs support arrow, Home and End keys. Connection addresses are metadata and are never contacted. Session-duration, retention and planning values are explicitly labelled policy records; they do not change authentication expiry, automatically delete data or enable hardware. Existing authentication, evidence and manager policies retain their actual enforcement.

## ORBIT source-to-target review

| Reviewed ORBIT destination | ReInspect implementation | Remaining gap |
| --- | --- | --- |
| `/admin/overview` | Stored property counts, setup workflow, separate disconnected fleet state | No live fleet activity provider |
| `/admin/queue` | Scoped mission request review; dispatch consistently disabled | Operational decisions remain with managers; no robot dispatch |
| `/admin/workflows` | Draft library, exact revision/station selection, save and validation, Maps link | Physical execution and fleet scheduling are uncommissioned |
| `/admin/maps` | Import, editor, zoom, annotations, inspector, save/reload, publish/clone; separate Mapping/Localization | No SLAM, live scans, localization command or 3D engine |
| `/admin/robots` | Actual stored inventory and recorded state; physical buttons disabled | Registration and operational maintenance remain in manager; no hardware transport |
| `/admin/reports` | Scoped stored counts and actual audit JSON/CSV export | No inferred distance, station performance or physical utilization |
| `/admin/users` | Scoped read-only account/role directory | No impersonation, billing or global tenant superadministrator console |
| `/admin/settings` | Five independently persisted sections and keyboard tabs | Deployment execution of metadata-only policies remains unimplemented |

The supplied handoff is design and review input, not evidence that acceptance tests passed. Existing licensed local fonts, API/auth helpers, badges/modals, robot visual and standard map projection are reused. The supplied new geometry utilities/tests are retained and tested. The industrial source, private maps and firmware are excluded from release artifacts.
