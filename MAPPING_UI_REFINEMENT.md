# Mapping workspace and map deletion

The existing administrator Maps & stations page is retained. Its Mapping tab uses a large occupancy canvas and compact independently scrolling control column. The controller is extracted from the existing Robot control implementation, preserving its exclusive ownership, speeds, input handling, lease deadlines and stop protections. No competing publisher or physical transport is introduced.

The right column orders connection/mapping state, mapping actions, manual controller and velocity information, collapsed on-demand camera, map name/save and advanced diagnostics. Opening the camera section does not start transmission. The existing explicit View live camera permission checks remain authoritative. Closing the section unmounts the viewer and releases its session without changing Jetson inference.

Occupancy cells render free white, occupied brown (#A64B18), unknown light grey (#E5E7EB) on a light background. Occupancy values, source PGM/YAML, resolution, origin and orientation remain unchanged. Walls and obstacles share the occupied class. First-valid-grid explored fitting, whole-map fitting, sharp cells, aspect-preserving zoom/pan, measurement, fullscreen and scale remain client-side display operations. Optional layers never invent missing pose, trajectory or LiDAR data.

## Safe library deletion

Each recovered-map card has a separate Delete map action below preview/assignment controls. An administrator must enter the exact map name and confirm. The backend requires property scope, an unchanged revision and an unassigned/unreferenced map. Assigned maps, draft references and other workspace references block deletion. Published map-version history remains protected by the existing archival workflow.

DELETE /api/v2/admin/map-library/{id} accepts revision, confirm_name and confirm_delete:true. It removes the map from the active library through an audited deletion marker; original private files remain retained for recovery. Detail/preview/assignment routes deny deleted records. Duplicate reimport cannot silently restore a deleted record. No operational map is deleted during testing or deployment; all 19 genuine maps remain present.

## Boundaries and evidence

The actual Jetson SLAM lifecycle and commissioned physical movement remain outside this UI update. Start/stop stay unavailable until a verified mapping interface and required commissioning exist. No pose, map-saving success, mission progress or calibration is fabricated. Saving an authenticated received grid creates a separate draft and never activates localization.

Focused checks: 32 map-library tests, seven overlapping deletion follow-ups, 11 map lifecycle tests, ten map-display/controller helper tests and TypeScript/build checks. Browser evidence for the requested 1366x768, 1536x864 and 1920x1080 layouts is in verification/mapping-refinement and screenshots/mapping-refinement. Screenshots use synthetic records in isolated storage. Genuine floor plans and operational screenshots remain private.
