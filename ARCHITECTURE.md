# ReInspect AI architecture

Four React 18 / TypeScript / Vite applications share one FastAPI service and an explicitly selected property database. FastAPI serves the built applications at `/admin/`, `/manager/`, `/resident/` and `/worker/`, REST at `/api/v1/`, and authenticated notification invalidations at `/api/v1/ws`. Shared components, bundled fonts, geometry and role-specific API helpers live in `shared/ui/`. No runtime import or absolute path into the original industrial project is required.

![Implemented ecosystem and physical integration boundary](docs/diagrams/01-complete-ecosystem.png)

## Application and authorization boundaries

An account has a defined role and active property memberships. The four browser applications keep separate bearer sessions; a manager token does not become an administrator session. Resident and worker onboarding additionally requires contact verification and approval. Property checks run at the backend; hiding navigation is never the access control.

`security.py` provides existing identity, role and property checks. `main.py` retains the established authentication interfaces; administrator, manager, resident, worker, delivery, mapping and scheduling routers own their corresponding workflows. The submission freeze checker protects the existing schemas, publisher reference and authentication definitions from accidental changes. A separate administrator diagnostics endpoint reads existing health records without granting administrators the manager-only endpoint.

## Durable data and workflow transitions

SQLAlchemy models and Alembic migrations define the database. Local SQLite uses foreign keys and WAL; database access goes through transactional sessions. Successful requests commit and failed requests roll back. Revision checks and stable idempotency keys guard sensitive task, map, delivery and schedule transitions.

A resident complaint links to a shared maintenance ticket. Manager assignment creates or updates the worker assignment. Worker acceptance, progress and repair evidence are reflected in the resident/manager views of the same records. Completion requests verification; it is not automatic closure. Human verification/review remains available when AI or physical inspection is unavailable. Reopening retains history. Notifications are durable records, with best-effort WebSocket invalidation and REST reads authoritative after reconnect.

Material deliveries have approval, reservation, receipt, failure and return records. A supplies request does not implicitly dispatch a robot. Repeated schedules create bounded requests pending approval, rather than approving or physically executing their own missions. Their occurrence IDs and revision checks avoid duplicate requests and stale map references.

## Mapping and storage

Administrator map import validates an occupancy image and matching metadata. Draft editing validates free cells, bounds, station/checkpoint geometry and restricted zones. Saved revisions have server-managed bundles under the selected map-storage root. Publication is immutable; restoring creates a new editable version rather than rewriting history. Managers consume published property-scoped geometry. Existing mission/map references remain attached to their original revisions.

Read-only mapping, pose, scan, footprint and frame-alignment contracts describe future hardware input. A stored map does not prove current localization, mapping or navigation. Missing or stale frame alignment suppresses drawing a purported live robot pose.

## Camera, inference and physical robot boundary

The physical computer is NVIDIA Jetson Orin Nano 8GB; the camera is the FINGERS 1080 Hi-Res USB webcam. Codex 1 owns its acquisition, AI, LiDAR and hardware integration. One existing acquisition owner must feed local inference and a privacy-filtered video branch. The application does not open a camera or run a second model.

Video is off by default. Explicitly authorised administrators/managers create bounded viewing sessions. Authenticated offer/answer signaling connects video-only WebRTC peers. The first qualified viewer creates transmission demand; the last leaving removes demand. Browser lifecycle cleanup, server expiry and publisher watchdogs provide independent stop paths. None stops local AI inference. Evidence is an explicitly requested, separately authorised single image; no continuous recording is introduced.

Frames require capture-age qualification before being labelled live; overlays additionally require actual per-peer frame association. The publisher reference supplies safe lifecycle/fan-out interfaces, but physical redaction, encoded timestamp association and real performance require Codex 1 acceptance. See the unchanged camera architecture and publisher contracts for exact semantics.

Existing physical-dispatch, live-control and hardware-command guards remain active. Prepared schedules, saved maps, registration and permission grants cannot bypass them. The read-only diagnostics page reports actual stored measurements with their freshness; missing encoder, odometry or commissioning evidence stays unavailable.

## Deployment and recovery

The default service binds only to loopback and runs one backend worker. Optional deployment templates describe a private HTTPS reverse proxy and a separately provisioned integration identity; they are inactive until reviewed and configured. No public exposure is activated. Origins are configuration, not bearer-bearing camera URLs.

Back up the database consistently together with runtime evidence, camera evidence, maps and the configured map-bundle root. Development fixtures and genuine property storage remain separate. The startup utility checks dependencies, environment, database and application health; shutdown targets only the selected project-owned service. See DEPLOYMENT.md for private network validation and rollback.

## Operating limits

SQLite and the single service are the current supported local deployment. Hardware commissioning, real Jetson video/model measurements, external delivery providers, multi-host scaling and field privacy tests remain separate acceptance work. No software test certifies those capabilities. The diagrams in `docs/diagrams/` label implemented functionality and pending physical integration explicitly.
