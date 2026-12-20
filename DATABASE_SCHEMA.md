# Database schema and persistence

SQLite is the verified deployment database. SQLAlchemy 2 models live in `backend/app/models.py`; foreign keys, WAL and a busy timeout are enabled by `db.py`. The default database is `.runtime/reinspect.db`. Evidence bytes live in `.runtime/evidence`; database rows contain generated filenames, provenance, media type, byte size and content hash.

Three Alembic migrations are included:

1. `53ee9d14debc`: initial relational property, identity, fleet and maintenance schema.
2. `682c20170544`: partial unique index preventing duplicate active work orders for the same property/checkpoint/category, excluding `CLOSED` and `REJECTED` rows.

Apply with `.venv/bin/python -m alembic -c backend/alembic.ini upgrade head`. Startup does this automatically. Schema downgrade is destructive and is not part of normal operation. Persistence and empty-database upgrade are verified by subprocess tests.

| Tables | Relationships / purpose |
| --- | --- |
| `properties`, `buildings`, `floors`, `units` | Property hierarchy; floors identify their map and revision; property settings are JSON |
| `roles`, `users`, `memberships`, `sessions` | Account roles, property/unit access and expiring hashed session tokens; membership is unique per user/property |
| `zones`, `checkpoints` | Floor polygons and named inspection targets with map-frame x/y/yaw |
| `robots`, `capabilities`, `telemetry` | Scoped fleet state, nullable sensor measurements, source labels and bounded moving history; capabilities unique per robot/name |
| `technicians` | Scoped assignee availability and department |
| `evidence` | Protected local media references and ownership |
| `tickets`, `complaints` | Shared maintenance work order and private resident requests linked to it |
| `assignments`, `ticket_history` | Technician completion notes/repair evidence and durable state changes |
| `missions`, `mission_events` | Approved intent, checkpoint route/progress, failure/completion and lifecycle log |
| `observations`, `verifications` | Idempotent event payload/hash and before/after evidence outcomes with explicit manager decision |
| `cleaning_schedules`, `cleaning_records` | Local-time intent schedules and simulated visited/missed checkpoints |
| `notifications`, `feedback`, `audit_logs`, `simulation_config` | Resident updates, own-request ratings, manager/system audit and fictional scenario controls |

Entities generally use generated string IDs and UTC ISO timestamps. Property-scoped rows reference `properties.id`. `observations.event_id` and user emails are unique. Tickets use SQLAlchemy versioning through `revision`; endpoint callers supply the revision they reviewed. Database foreign keys supplement API scope/correlation validation.

Settings are stored without a new migration in `properties.settings`: address/type/time zone/working hours, default issue priority and retention policy. Section saves merge fields without deleting other settings. Required verification/human review cannot be disabled. Retention values are policy records; automated evidence/work-order deletion is not implemented. The moving telemetry sampler keeps at most 1,000 saved samples per robot.

The initial seed creates only fictional property/location/account data when the database has no property. The demo reset deletes selected fictional workflow rows while preserving accounts, configuration and uploaded evidence. For a consistent private backup, stop the server and copy the complete default `.runtime` directory. Restoring just the database without evidence files can leave missing captures. See `INSTALLATION.md` for custom-path considerations.

## Manager production migration

`c126d1900003` adds `workspace_state` (explicit production marker) and `management_records` (property-scoped manager metadata with a unique property/kind/subject constraint). It does not delete or rewrite existing operational tables. This holds deadlines, private notes, technician profiles, occupancy metadata, inactive connection configuration, pending invitations and mission-intent metadata. Existing ticket relationships and optimistic revision checks remain authoritative.

Clean manager storage is a separate database. Bootstrap copies only active manager identity/password hashes; development fixture accounts/operational records stay in `.runtime`. Migrations are applied to the target storage selected by startup, with no absolute industrial source dependency.


## Administrator extension (current release)

The fourth role application is `/admin/`, served from the same integrated backend as manager/resident/worker. Migration `c126d1900010` adds property-scoped `admin_map_versions`, `admin_workflows` and `admin_settings`, plus an administrator role definition without creating an account. API routes under `/api/v1/admin` require an independently provisioned admin user and active property membership. Offline PGM/YAML import, draft edits and immutable compare-and-swap publication produce versioned maps and fresh active checkpoint IDs; old checkpoint/mission references remain. Workflow validation pins the exact current property/floor/map/revision. Five settings groups save independently with optimistic revisions. No administrator API dispatches a robot, opens a hardware connection or starts mapping/localization. See ADMIN_IMPLEMENTATION.md, CODEX1_MAPPING_HANDOFF.md and the generated OpenAPI/schema files for exact inputs and remaining interfaces.

## Ecosystem relational extension

Migration0011 preserves all prior rows and adds map description/source-version/archive metadata and scoped mapping-session preparation. The source-version self-reference is an enforced named foreign key. A partial unique index prevents multiple prepared sessions for one floor. Map bundles use a server-managed directory separate from the canonical relational metadata; user input is never a filesystem destination.

Migration0012 adds `workflow_schedules` and `workflow_occurrences` with unique schedule/ordinal identity, optional canonical mission reference and existing delivery IDs. Task/assignment/technician references in `support_requests` become nullable to represent genuine independent replenishment without false complaints. Existing values and FKs remain intact. Revision/fencing guards preserve transactional status changes. `verification/ecosystem/database-relationships.json` inventories all49ORM tables and foreign-key declarations; migration tests also exercise the actual frozen SQLite schema.

Apartment requests use scoped ManagementRecords; verified unit assignment updates the existing membership with a compare-and-swap condition and audit history. Notifications are soft-deleted independently of operational entities. Operator grants/fixture commissioning use scoped records; short exclusive control leases/requests exist only in the isolated memory runtime and cannot persist a physical motion command.
