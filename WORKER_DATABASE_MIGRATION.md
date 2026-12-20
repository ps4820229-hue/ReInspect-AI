# Worker database migration

Revision `c126d1900005` follows the completed resident migration `c126d1900004`. It extends technicians, assignments, notifications and contact challenges, adds the worker role and four linked tables: worker_invitations, worker_updates, support_requests and reinspection_requests. Legacy technician IDs and assignment attribution are preserved; completed legacy assignments become repair_submitted instead of new offers.

Before deployment, stop the project-owned service and use SQLite's backup API to produce a consistent backup of each actual workspace. Run `scripts/check-migration.py SOURCE_DB NEW_DISPOSABLE_COPY` with the project's Python interpreter to verify upgrades on copies first. The script compares every old column and row, permits additive role definitions in the original roles table, and checks foreign keys. It refuses to overwrite an existing destination.

Upgrade using `.venv/bin/python -m alembic -c backend/alembic.ini upgrade head` with the intended REINSPECT_RUNTIME and DATABASE_URL. Startup scripts also upgrade automatically. Fresh installations reach the same schema. The downgrade deliberately refuses destructive deletion; recovery means restoring the consistent pre-upgrade database and matching source checkpoint.

Never copy QA users or QA databases into production. Production and development remain independent. Runtime paths are derived from the extracted project root, and no original industrial filesystem path is required.

Current release head is c126d1900010. Subsequent additive migrations add usernames(0006), read-only device health(0007), delivery lifecycle(0008), explicit membership policy(0009) and administrator map/workflow/settings storage(0010). Contact-policy normalization is an explicitly checked transition, not data deletion. Existing rows were verified on copies and live storage; see verification/admin-migration-preflight.json and verification/admin/live-upgrade.json.
