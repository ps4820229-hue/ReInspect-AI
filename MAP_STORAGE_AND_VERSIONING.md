# Map storage and version management

Map identity (`map_id`), immutable geometry revision (`map_revision`) and optimistic record version (`revision`) are separate. A renamed map keeps its geometry revision. Duplicating or restoring geometry always generates a new map revision and records `source_version_id`. Existing missions retain their original map/revision/checkpoint identities and route. Publishing never retargets a historical mission.

## Save and activation

The Save map dialog includes map name, selected property/building/floor, description, server-generated revision, read-only managed storage destination, save-as-new-revision and optional activation. Scope cannot be changed on a stored revision; choose the correct floor before importing. New maps are imported from a validated PGM/YAML pair. Unsaved stations are validated again on save, including rotated coordinates, finite values, bounds and known free cells. Publication requires saved annotations and a compatible current floor base revision, and refuses queued/running missions on the floor.

A saved map is acknowledged only after the database flush and revision bundle persistence succeed. Storage failures return 503 and roll back database changes. If activation subsequently fails, the dialog explicitly reports that the draft was saved while activation was not completed. It does not report a failed activation as active.

## Server-managed storage

Set the process environment `REINSPECT_MAP_STORAGE` to an operator-controlled directory before startup; the default is `<selected runtime>/map-storage`. This is a deployment setting, not a request field. No client supplies paths. API responses expose a destination label and map identities, never the host filesystem root. Existing manager image routes retain their runtime PNG cache for backward compatibility; moving the bundle location does not change or connect industrial source paths.

Bundles live under server-generated map ID / optimistic record revision. Each complete bundle is staged in a temporary sibling directory, file contents flushed, then renamed into place. An existing bundle is never silently overwritten. Database rollback may leave an unreferenced complete bundle after an interrupted transaction; recovery should retain or quarantine these until database reconciliation, not infer map existence from directories. Back up both database, managed map storage and runtime map image cache together.

| File | Stored data |
| --- | --- |
| `occupancy.pgm` | Canonical trinary occupancy raster, unknown retained |
| `metadata.yaml` | Relative `occupancy.pgm`, resolution, origin/yaw and canonical trinary thresholds |
| `stations.json` | Version-bound station annotations with world/cell coordinates |
| `checkpoints.json` | Separate checkpoint annotations and published checkpoint identities |
| `restricted-zones.json` | Version-bound polygons when present; an empty collection means none recorded, not imported legacy zones |
| `revision.json` | Scope, map identity/revision, record revision, lifecycle, name, description, lineage, dimensions and transform metadata |
| `mapping-session.json` | Explicitly unavailable session payload when no mapping adapter has supplied supported session data |

Exports preserve occupancy classification and coordinate geometry, rather than claiming byte-for-byte preservation of the original grayscale image. Canonical exported YAML uses negate 0, free threshold 0.25 and occupied threshold 0.65; original validated import metadata remains in the map database. Unknown cells are exported with gray 127. PGM/YAML exports are a matched pair; the image filename must remain `occupancy.pgm` if manually saving them.

## APIs

All routes below have prefix `/api/v1/admin` and require an administrator bearer plus property membership. Every mutation uses the current `revision` for optimistic concurrency.

| Route | Behavior |
| --- | --- |
| `POST /maps/import` | Multipart property/floor/name/optional description/image/yaml_file; independent draft |
| `PUT /maps/{id}` | Save name, description and validated annotations on a draft |
| `PUT /maps/{id}/metadata` | Rename/edit description without changing geometry or historical references |
| `POST /maps/{id}/clone` | Duplicate as a distinct draft map revision |
| `POST /maps/{id}/restore` | Restore any earlier/archived geometry as a distinct draft; no in-place historical activation |
| `POST /maps/{id}/publish` | Validate and atomically select this draft as active floor revision; manager map updates in the same transaction |
| `POST /maps/{id}/archive` | Archive an inactive revision; active floor revision and prepared-session map are protected |
| `GET /maps/{id}/export/zip` | Download complete canonical bundle |
| `GET /maps/{id}/export/pgm` | Download occupancy image |
| `GET /maps/{id}/export/yaml` | Download matching metadata |

To select a previous revision as active, restore it into a new draft, inspect/validate its annotations, then publish that new revision. Old map and mission references remain unchanged. A cloned geometry draft is based on the current floor version, so concurrent floor publication is still rejected by compare-and-swap.

Publishing inserts new checkpoint IDs, retires old shared checkpoints without altering their coordinates, clears unversioned inventory pose caches and updates the same manager ManagementRecord map. Notifications are deduplicated by published map revision and recipient. No separate manager import is needed. All these operations affect application configuration only; physical dispatch and live connection remain false.

## Validation and limits

Four isolated lifecycle tests cover export/reimport equality, Tamil map metadata, separate annotations, lineage, old revision archive/restore, active archive rejection, optimistic conflict, no arbitrary path input, restricted role access, rollback after storage failure and disconnected session transitions. Existing administrator geometry/publication tests remain applicable. Live SLAM save/finish/resume, scan/frame/odometry ingestion and physical localization are hardware integration dependencies and are not represented as completed.

## Restricted-zone integration

Drafts now accept `restricted_zones` alongside points, with bounded named simple polygons (3–100 distinct integer cell vertices, at most 100 zones). The server rejects unknown IDs, invalid/out-of-grid/occupied/unknown vertices, zero area, self intersections and stations/checkpoints on or inside a restricted polygon. The inspector edits vertices and displays an independent polygon overlay; Save map persists them in the version bundle. Coordinates are computed using the same yaw-aware cell-center transform as stations.

Publication creates canonical property/floor-scoped `Zone` rows and `ManagementRecord(kind=map_zone)` links containing the exact administrator version and map revision. The published map payload carries only that revision's restricted zones for the manager renderer; unrelated legacy polygons are not silently assigned to a new map. Clone/restore generates fresh zone identities while preserving geometry. Previous Zone rows and revision bundles remain historical records. Restricted-zone enforcement against future physical planned paths remains a commissioning/planning integration requirement; no physical execution is enabled here.

Six additional isolated tests cover canonical shared-zone identity, exact revision links, zone bundle roundtrip, rotated coordinates, clone identity separation and invalid/containing polygons.

Latest focused run: `.venv/bin/python -m pytest tests/test_admin_workspace.py tests/test_mapping_lifecycle.py -q` — **48 passed** (37 retained administrator checks plus 11 mapping lifecycle/contract cases), one existing Starlette AnyIO deprecation warning. `node --test tests/mapping-telemetry.test.mjs` — **6 passed**. Fresh empty SQLite upgrade through `c126d1900011` passed with an empty foreign-key integrity check and the prepared-session unique index present. These are software results, not hardware connection or browser interaction claims.

Migration lineage hardening: migration0011 now creates the named database self-foreign-key `fk_admin_map_versions_source_version_id` through Alembic batch alteration, matching the ORM relationship. `tests/test_mapping_migration.py` passes **2 isolated migration tests**: fresh creation verifies the actual foreign-key/index graph; upgrade from0010 preserves exact existing property/user/building/floor/robot/checkpoint/map/workflow/mission row values, initializes only the three new nullable/default metadata fields, and proves an invalid source-version write fails without changing historical mission references. No live database was used for these checks.
