# Mapping UI integration requirements

The application extends the existing maps, manual controls, mission requests, patrol schedules and material-delivery workflows. Physical command transmission remains disabled. This document grants no commissioning or movement authority.

## Existing connection and handoff

An authenticated SFTP attempt with the independently pinned host identity could not retrieve `CODEX2_EXISTING_AMR_INTEGRATION.md`: the remote account rejected the available authentication. The existing tunnel, TLS configuration and all Jetson services were left unchanged. These requirements are prepared locally for the existing handoff directory when separately authorised authentication becomes available. No password, token, private key or actual deployment address is included.

## Inbound application contract

Use [MAPPING_INTEGRATION_CONTRACT.json](MAPPING_INTEGRATION_CONTRACT.json) and [the generated mapping schema](shared/contracts/mapping-integration-v2.schema.json). Existing v1 endpoints and schemas remain compatible. New mapping intake requires an explicitly provisioned, unexpired `mapping_telemetry` capability on the existing property/robot/device binding. No such operational permission was silently added.

- Administrators prepare a named mapping workspace for an existing floor and registered robot. This records scope; it does not start SLAM.
- A publisher may submit a genuine bounded occupancy grid to `POST /api/v2/integrations/mapping/sessions/{id}/grid`. The administrator explicitly saves the received artifact as a new draft; saved maps are not overwritten.
- `POST /api/v2/integrations/mapping/telemetry` accepts qualified occupancy or map-frame pose for an existing matching map version. Origin, yaw, resolution and dimensions must match.
- Use top-left row-major trinary cells. Convert ROS OccupancyGrid bottom-up rows exactly once. Do not reorient metric origin or invent unknown/free cells.
- Pose overlays require fresh localization and contemporaneous transform evidence belonging to that pose. Stale or unqualified data is not shown as live. Raw LiDAR remains a separate on-demand sensor view.

## Information required from Codex 1

Provide the verified running ROS distribution, node and message/action/service names, frame identifiers, lifecycle capabilities, timestamp basis and transforms. Include actual supported mapping start/stop/save/pause behavior, map-save acknowledgments, map loading and initial-pose application behavior. Describe navigation feedback, genuine planned paths, cancellations, failures and terminal event identities. No topic names are prescribed by the application.

Before any motion adapter is enabled, supply independently verified emergency-stop, controller/communication watchdog, exclusive operator, timeout, safe-cancel and commissioning evidence. The current application cannot activate physical movement through a configuration flag.

## Planning and inspection

Saved requests pin the current published map and named waypoint orientation. Patrols retain waypoint order, dwell, finite recurrence and optional parking, using the existing schedule engine. A mission request remains pending review without a fabricated route, progress, ETA or completion. Zone configuration explicitly states that navigation enforcement is unverified.

AI observations must use the genuine pose at capture time, with the matching map version and qualified timestamp/transform provenance. If unavailable, retain unknown/unverified location. Manager evidence review and independent maintenance location confirmation remain mandatory.

Material handling continues to require explicit authorised loading and receiving confirmations. Payload limits come from existing measured hardware capability records. No autonomous loading, unloading or delivery completion is claimed.

## Deployment handoff status — 20 December 2026

The latest validated application backend and all four interfaces are deployed on the existing application laptop. The existing tunnel, TLS, accounts, publishing bindings and camera permissions were preserved. The operational property currently has no registered occupancy-map versions; do not infer a map or localization from its existing floor reference or raw LiDAR. No mapping capability was added to the integration identity. The pinned Jetson identity is verified, but current noninteractive SSH/SFTP authentication is rejected; use the supplied checksummed mapping handoff archive through an existing trusted session. `MAPPING_API_OPENAPI.json` is a focused projection of the deployed server API and complements the versioned integration schemas. This deployment update supersedes earlier statements that the live application had not yet been updated.
