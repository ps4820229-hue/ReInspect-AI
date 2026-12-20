# Manager UI changelog

## Manager production edition — 19 December 2026

- Added an independent manager startup on loopback port 8790 with clean, explicitly marked storage; retained the existing account login and untouched development records on 8787.
- Implemented the 72px/256px navigation architecture, pinned preference, portal tooltips, keyboard search, light/dark themes, mobile drawer and focus handling.
- Reworked all 13 manager views: Overview, Property map, Robots, Missions, Complaints, AI inspections, Work orders, Verification, Cleaning, Residents, Technicians, Reports and Settings.
- Added industrial AMR and architecture/scanning SVG assets, actual equipment-photo uploads and honest offline inventory details.
- Added occupancy-map import, safe ROS YAML parsing, resolution/origin/yaw handling, protected map images, configured checkpoints/zones/docks, selection, layers, pan and zoom/fit. Pending/active mission requests prevent silent map replacement.
- Added `ManagementRecord` and `WorkspaceState` with Alembic revision `c126d1900003`, preserving existing model relationships. Manager-only metadata holds due/escalation dates, internal notes, technician contacts, map metadata, configuration-only endpoints and mission scheduling intent.
- Added manager assignment/reassignment, deadline/SLA presentation, instructions, audit notes and explicit on-behalf labeling. Existing repair and final-closure services remain authoritative.
- Added mission-intent recording without approval/dispatch, capability-gated cleaning and pending-delivery invitation records without pretending email was delivered.
- Added filtered JSON/CSV/PDF reports with undefined metrics represented by N/A and timezone-aware SLA comparison.
- Extended the shared event contract with optional validated normalised bounding boxes. Empty/omitted boxes preserve legacy event hashing. Added a camera-service manifest schema and a Codex 1 production-integration handoff.
- Added production-storage, access, map, mission, report and contract tests; kept resident source/dist byte-identical.

Production ingestion, hardware connectivity, invitation delivery/acceptance and automatic retention remain unimplemented/disabled as detailed in `MANAGER_FEATURE_MATRIX.md`. No physical robot, serial port, navigation stack or Jetson service was operated.
