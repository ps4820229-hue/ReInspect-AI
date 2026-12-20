# Private recovered map library

The existing administrator Maps & stations page supports multiple PGM/YAML uploads and a recovered map ZIP. New maps enter a property-scoped, administrator-only unassigned library. Filenames are retained as provenance; they never become server filesystem paths or imply a floor association.

The importer validates bounded multipart bodies, ZIP member names and file types, CRCs, supplied SHA-256 manifests and strict ROS trinary metadata. It never extracts ZIP entries. Links, traversal, absolute paths, ambiguous names, encrypted entries, unsupported files, orphan images, aliases and invalid metadata are rejected. Validation of every selected pair finishes before any library record is inserted. A recovered export with `portable/` imports only those pairs after whole-archive validation; originals and provenance remain reference material.

Limits: 50 pairs per upload, 200 archive entries, 64 MiB request, 96 MiB expanded content, 8 MiB/one million cells per PGM, 16 KiB per YAML and 20 million cells per batch. Nested relative image references are matched only to uploaded archive members; no external file is resolved. PNGs supplied in the archive are never used as occupancy sources. Thumbnails and full previews are generated from the validated PGM raster. ROS resolution, dimensions, origin and yaw remain unchanged.

A canonical SHA-256 includes normalized occupancy geometry and the raster preview, distinguishing identical imagery with different metric calibration. Exact source PGM/YAML hashes are retained as well. Duplicate maps within the same property are skipped, including equivalent P2/P5 encodings. Deterministic record identities prevent concurrent duplicate insertion.

Administrators may inspect, compare, zoom, pan, measure and view maps fullscreen. Floor assignment requires choosing an existing floor and confirming its genuine association. It creates a new draft without changing the active floor revision. Existing station/waypoint editing, optimistic revision checks and explicit publication confirmation remain in the map editor. Import, preview, assignment and publication do not start SLAM, establish localization or transmit physical navigation commands.

## API

All routes below require existing administrator authentication and property scope:

- `GET /api/v2/admin/map-library?property_id=...`
- `POST /api/v2/admin/map-library/import`: multipart `property_id` and repeated `files` fields.
- `GET /api/v2/admin/map-library/{id}`
- `GET /api/v2/admin/map-library/{id}/image?thumbnail=true`
- `POST /api/v2/admin/map-library/{id}/assign`: `revision`, `floor_id`, `confirm_assignment: true`.

The existing management-record table stores versioned library metadata and geometry; no database migration is needed. Original uploaded bytes and generated PNGs stay in the private runtime `map-library` directory. Public release collection/verifier rules and Git ignore rules explicitly exclude map-library, private-maps and recovered-maps directories. Never copy genuine map screenshots, exports, catalogues or runtime backups into public documentation or competition assets.

## Camera status correction

Camera hardware health, viewing authorization and publisher readiness are separate. `GET /api/v2/camera/robots/{robot_id}/status` wraps the unchanged legacy API. Additive status fields report `hardware_status`, `hardware_reported_at`, `viewing_authorization`, `viewing_status` and `publisher_ready`. Existing response fields and admission checks remain compatible. Fresh authenticated physical health or a fresh bound publisher can establish camera connectivity. A connected camera with an expired grant displays **Camera connected** and **Viewing permission expired**. Stale/unknown hardware is labelled separately; it is not silently treated as offline. Hardware capture FPS does not prove browser streaming FPS. No grant is extended and video remains off until an authorized request.

## Integration findings

Mapping workspace creation currently stores configuration only. SLAM start/stop and initial pose application remain disabled without a verified adapter. Genuine pose/transform input has not established localization. Navigation planning requires an explicitly published map; unassigned recovered assets do not satisfy that requirement. Pickup/delivery locations require genuine administrator-defined stations on the correctly associated draft/published floor. No locations are inferred from filenames. Previous Nav2 evidence is provenance, not a fresh commissioning or current-map validation result.
