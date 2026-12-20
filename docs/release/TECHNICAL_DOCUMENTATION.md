# ReInspect AI — technical documentation

Prepared 20 December 2026. Scope: the existing property application and its software integration boundaries. Codex 1 is independently completing Jetson connectivity; this document does not claim to inspect or alter that active work.

The current distribution’s actual checks belong to [Release validation](RELEASE_VALIDATION.md). [The capability matrix](CAPABILITY_AND_ACCEPTANCE_MATRIX.md) separates implementation, exercised software behavior and remaining acceptance. Historical test counts are not hardware benchmarks.

## 1. Property management architecture

ReInspect has four React/TypeScript/Vite applications: administrator, manager, resident and worker. FastAPI serves their production builds at `/admin/`, `/manager/`, `/resident/` and `/worker/`. Shared UI and domain helpers support consistent navigation, form behavior, camera viewing and map context. The resident and worker applications have separate routes and English/Tamil preferences.

All applications use one backend and shared durable domain records. SQLAlchemy models represent accounts, property memberships, complaints, assignments, evidence, maps, workflows and integration records. Alembic applies ordered schema migrations. The supported local deployment uses SQLite with foreign-key enforcement and configured private filesystem storage. A request transaction commits a successful change or rolls it back after failure.

REST reads are authoritative. Durable notification records can trigger best-effort authenticated WebSocket invalidations; a reconnecting browser refreshes server state rather than assuming that every notification was delivered. Shared UI does not confer shared authority: role, property, ownership and state-transition checks occur on the server.

![Property ecosystem and pending physical boundaries](architecture/01-complete-ecosystem.png)

Sources in the complete repository: [architecture](../../ARCHITECTURE.md), [models](../../backend/app/models.py), [database](../../backend/app/db.py), [API documentation](../../API_DOCUMENTATION.md).

## 2. AMR hardware architecture

The specified edge computer is **NVIDIA Jetson Orin Nano 8GB**, with a **FINGERS 1080 Hi-Res USB webcam**. No Intel RealSense dependency or depth-camera assumption is required. LiDAR, low-level controllers, encoders, odometry, localization and navigation belong to a separately commissioned hardware integration.

The application host owns coordination, access checks, storage and browser experiences. The Jetson owns local camera acquisition and AI processing through Codex 1’s service. Passive network messages can report measurements or request authorised evidence delivery; receiving them does not open a serial port or create robot command authority.

| Boundary | Implemented here | Physical acceptance required |
| --- | --- | --- |
| Hardware identity | Scoped registration and binding records, including staged unknown-location inventory. | Confirm actual installed hardware and stable device identities. |
| Camera | Session/signaling interfaces, metadata handling and shared viewer. | USB acquisition, encoding, frame timing, privacy filtering and resource measurements. |
| LiDAR | Bounded raw scan reception and diagnostic display. | Actual driver behavior, calibration and safe use by the local robot stack. |
| Localization | Attributed read-only reports with map identity checks. | Independently verified physical transforms and localization reliability. |
| Mobility and cargo | Reviewable software planning and lifecycle guards. | Safety functions, navigation, payload and explicit physical authorisation. |

![Hardware responsibilities](architecture/02-jetson-hardware.png)

No robot speed, payload, battery runtime or safety certification is asserted. Sources: [hardware specification](../../HARDWARE.md), [cargo requirements](../../CARGO_HARDWARE_REQUIREMENTS.md).

## 3. AI processing and evidence pipeline

The intended on-device pipeline uses one acquisition owner. During authorised inspection, local AI consumes that source independently of browser viewing. Model identity, version, hash, capture identity and known timestamps accompany selected observations. The application does not load a second model or infer a confidence value when none is supplied.

The additive v2 passive interface requires a dedicated integration principal, active property membership, exact device binding and capability. A property manager separately grants a bounded passive inspection session with a purpose and current privacy digest. Registration alone is insufficient. Ingestion rechecks expiry, revocation, binding revision, manager scope and privacy configuration.

An immutable passive observation enters a review queue. It is a model recommendation, not a confirmed defect, automatic ticket transition or robot command. Unknown map references remain null and unknown camera orientation remains `UNKNOWN`. A supplied map label is not proof of alignment. Configured world privacy zones continue to fail closed when verified physical alignment is absent.

Optional evidence requires its own capability and exact association to the accepted event. The publisher computes SHA-256 over the actual image bytes submitted. The backend checks identity and hash, bounds and decodes the image, strips metadata through re-encoding, and stores a private derivative with both input and sanitized hashes. Retrieval is authenticated and scope-checked; it is not a public image URL. Reusing immutable identities with altered content is rejected. These checks establish software provenance, not model correctness or an independent attestation of the original camera scene.

Key routes include `POST /api/v2/integrations/passive-observations`, `POST /api/v2/integrations/passive-evidence` and scoped manager review/session endpoints. Existing v1 inspection and repair-verification interfaces retain their existing behavior.

Sources: [passive AI v2 contract and lifecycle](../PASSIVE_AI_V2.md), [AI model boundary](../../AI_MODELS.md), [v2 schemas](../../shared/contracts/v2/).

## 4. On-demand camera streaming

Opening a dashboard performs no automatic video session creation. An explicitly authorised administrator or property manager selects **View live camera**. The server validates the human login, role, property, explicit robot grant, policy and fresh publisher state. Residents and workers are denied at the backend. Publisher identities cannot use the human viewer boundary.

Authenticated signaling negotiates video-only WebRTC peers. One shared acquisition owner supplies both local AI and a privacy-filtered media branch. The first qualified viewer creates demand; the last leaving removes transmission demand. Each viewer has a separate bounded session. Closing a peer must never stop inference, camera acquisition needed by inference or robot navigation.

The default viewing target is 640×480 at up to 15 FPS. It is a configured profile, not a measured result. Bounded queues discard old media rather than accumulating delay. Higher quality requires measured capacity and a reviewed contract extension. Local AI and navigation take priority over viewing.

Cleanup is layered: browser stop/unmount, inactivity and lost-connection handling; backend expiry and permission rechecks; and a publisher transmission lease with an independent watchdog. The documented session maximum is ten minutes, viewer heartbeat deadline 45 seconds and publisher lease at most 15 seconds. Browser closure alone is never the only cleanup mechanism.

The viewer shows robot identity, camera state, measured FPS, qualified frame time, latency when its timebase supports measurement, fullscreen, permitted overlays and authorised still evidence. Exact frame/RTP association prevents displaying an unrelated latest detection over a different decoded image. A stalled stream loses its live presentation; the previous frame must not remain labelled live. Missing clocks, measurements or media produce unavailable values and a clear offline state.

No microphone, audio capture, continuous video recording or anonymous stream endpoint is introduced. Still-image evidence requires a separate explicit request and permission. The backend cannot prove real privacy redaction inside encrypted media: on-device enforcement and acceptance remain required.

![On-demand camera architecture](architecture/04-on-demand-streaming.png)

Sources: [camera architecture](../../LIVE_CAMERA_ARCHITECTURE.md), [publisher contract](../../JETSON_CAMERA_STREAM_CONTRACT.md), [camera API](../../CAMERA_API_SPECIFICATION.md), [metadata v2](../CAMERA_METADATA_V2.md).

## 5. LiDAR and localization compatibility

The passive v2 receiver accepts raw physical scans in the declared laser frame. Angles use radians and ranges use metres. Invalid driver samples remain JSON `null`; they must not be invented as zeros or maximum-range hits. The bounded diagnostic stream is separate from the local mapping/navigation transport.

The receiver requires the appropriate bound device capability, event and boot identities, increasing sequence and capture timestamps with an explicit clock basis. Exact retries are idempotent; conflicting identities and retired boot replays are rejected. Capture and backend receipt times remain distinct. Retention is bounded; this endpoint is not continuous archival scan recording.

The raw viewer labels sensor axes and clears points when stale or the clock is unverified. A received point cloud does not establish laser-to-base, odometry-to-map or any other transform. Localization reports require compatible registered floor/map/revision references. This boundary explicitly reports that map alignment is unverified and physical execution is disabled; it does not write an operational pose.

Source contracts: [sensor v2 documentation](../SENSOR_INTEGRATION_V2.md), [raw scan schema](../../shared/contracts/v2/sensors-raw-lidar.schema.json), [localization schema](../../shared/contracts/v2/sensors-localization.schema.json).

## 6. Maintenance lifecycle

A resident complaint links to a shared maintenance ticket. Manager triage and assignment identify the responsible worker. The worker accepts assigned work, records progress, requests clarification or materials, and submits repair evidence through permitted transitions. Backend ownership and revision checks protect these actions.

Repair completion requests verification. It is not automatic closure and does not prove a successful repair merely because an attachment exists. Human review remains available when physical inspection or AI is unavailable. Resident updates and supported reopening retain the history. A private passive observation review is a separate workflow and does not silently change the maintenance ticket.

![Maintenance lifecycle](architecture/07-worker-maintenance.png)

Sources: [worker architecture](../../WORKER_APP_ARCHITECTURE.md), [worker services](../../backend/app/worker_services.py), [resident APIs](../../backend/app/resident_api.py), [manager APIs](../../backend/app/manager_api.py).

## 7. Repeated transportation workflow

Material transportation reuses the established material request, delivery, checkpoint and mission entities. A plan records pickup, ordered destinations, optional return, materials and quantities, assigned robot, loader, recipient, working time and finite repeat rules. Planning does not create a second inventory system or fabricate a maintenance complaint.

The shared scheduler creates bounded occurrences pending the applicable review/release. A repetition is not a reused receipt: each cargo occurrence has distinct delivery identities, packing verification, actual loading confirmation and recipient confirmation. Only the assigned active loader or recipient may perform the corresponding action. Missing or incorrect cargo pauses later repetition and preserves discrepancy history.

Revision checks and stable occurrence identity protect stale edits and duplicate releases. A failure or timeout does not invent successful arrival. Cancelling future occurrences retains completed history; it does not claim that an active physical robot has stopped. The public physical fleet event boundary remains guarded independently of ordinary telemetry, login or stored capability declarations.

Software tests exercise multi-trip lifecycle logic in isolated storage. They do not establish any actual cargo movement.

Sources: [material transportation](../../MATERIAL_TRANSPORTATION.md), [delivery lifecycle](../../DELIVERY_WORKFLOW.md), [recurring engine](../../RECURRING_MISSION_ENGINE.md), [mission coordination](../../MISSION_COORDINATION.md).

## 8. Mapping, stations and workflow configuration

Administrators import compatible occupancy data and metadata, edit draft geometry and configure stations/checkpoints and restricted areas. Bounds, free-cell and geometry validation occur before relevant changes are accepted. Publication creates a fixed map revision. Restoring history creates a new editable draft rather than rewriting a published version.

Managers consume published scoped context. Historical missions and evidence keep their original map references. A valid map file, station or route plan is not proof of current physical localization or a safe path. Unknown or stale alignment suppresses purported live map placement.

Sources: [map storage and versioning](../../MAP_STORAGE_AND_VERSIONING.md), [live mapping boundary](../../LIVE_MAPPING_ARCHITECTURE.md), [mapping implementation](../../backend/app/mapping.py).

## 9. Role-based access

| Identity | Principal responsibilities | Boundaries |
| --- | --- | --- |
| Administrator | Property configuration, access, maps, stations and integration bindings. | Live viewing still needs explicit grant and policy; no automatic movement authority. |
| Manager | Maintenance decisions, worker assignment, material planning, review and authorised inspections. | Property scope and specific permissions still apply. |
| Resident | Own permitted reporting, timeline, feedback and preferences. | No fleet control, live camera or private sensor review. |
| Worker | Assigned work, permitted support/material actions and evidence. | No live camera or broad property administration. |
| Integration service | Exact device capabilities and authorised ingestion/publisher functions. | No human dashboard authority, arbitrary device substitution or command rights. |

Backend authentication, active memberships, property scope, record ownership and workflow state are independent checks. A visible menu is not the permission boundary. Each role application keeps its own browser session, and an administrator login is not implicitly a manager review session.

No credentials belong in source, URLs, screenshots, diagrams or release archives. A deployment must configure its own protected secrets and review its session, origin and transport settings. Software distribution does not authorise public exposure.

Sources: [security implementation](../../backend/app/security.py), [integration access v2](../../backend/app/integration_access_v2.py), [security guide](../../SECURITY.md).

## 10. Deployment, installation and updates

The portable project includes all four frontend sources, backend, migrations, schemas, adapters, simulator and startup utilities. No runtime import from the industrial reference project is required. Installation must use the documented supported Python/Node dependencies and build the applications or use the included built assets according to the chosen package instructions.

The local baseline uses one backend worker, an explicitly selected runtime and private file storage. HTTPS, trusted origins and any SSH-based network route are deployment configuration. This release preparation must not change the active Jetson connection, existing API contracts, transport policy or hardware services. A web signaling connection alone does not establish a WebRTC media route.

Desktop packaging is a local entry point into the same application architecture. Its launcher/startup, server ownership, single-instance behavior, connection monitoring, shutdown and browser fallback must be verified in the final release report. Packaging must not terminate unrelated services or turn an external service into an owned process.

Before updating an existing deployment, stop only the relevant owned process as required by the documented procedure, create a consistent backup, apply migrations through the established tooling and verify application health. Preserve account identities, memberships, property data, private evidence, map bundles and integration configuration. Do not replace an existing database with a seeded example.

New v2 migrations are additive and have explicit downgrade paths for their added tables. Downgrade removes new history and must be preceded by an export/backup if that history must be retained. It does not imply that every older migration in the project is reversibly lossless. Private evidence files require coordinated recovery and are not silently deleted by database rollback.

Sources: [installation](../../INSTALLATION.md), [deployment and rollback](../../DEPLOYMENT.md), [testing](../../TESTING.md), [final release validation](RELEASE_VALIDATION.md).

## 11. Hardware commissioning requirements

This document provides no activation procedure. Physical movement remains disabled and must not be enabled as part of release preparation. Before any later operational acceptance, the responsible hardware team must separately establish:

1. Genuine hardware identities, intended property/floor and approved capture areas.
2. Protected transport, independently trusted endpoints, narrow capabilities and credential handling.
3. Measured clock synchronization, actual source timestamps and replay/restart handling.
4. Real privacy filtering before media/evidence leaves the Jetson, including fail-closed spatial uncertainty.
5. Single camera ownership, local inference independence, viewer cleanup and fault behavior.
6. Physical LiDAR calibration, transforms, odometry and localization evidence.
7. Independent stop/safety behavior, reviewed command authority and manufacturer/integrator requirements.
8. Measured resource load, safe network failure behavior and property-specific operational approval.

Registration, a passing heartbeat, accepted raw scan, saved map or successful file transfer cannot substitute for those checks. Application tests do not certify electrical, mechanical, functional safety or privacy compliance in a physical property.

## 12. Verification, limitations and existing work

The recorded v2 milestone passed 576 backend tests, 59 JavaScript tests and 318 responsive cases, with separate 20-test credential utility and 14-test publisher runs. The publisher checks include software-generated WebRTC input. These are not additive totals of unique behavior and do not measure physical camera or robot performance. The current package’s [release validation](RELEASE_VALIDATION.md) supersedes historical counts where it records newer runs.

Known unmeasured capabilities include physical model accuracy, camera FPS/latency, calibrated map alignment, navigation, cargo capacity, long-duration recovery, large deployment capacity and field maintenance outcomes. The current single-host storage model has not demonstrated distributed reliability. Backup restoration and privacy retention must be tested for the actual deployment.

Selected ORBIT interface components and visual patterns were adapted as documented in [existing-work disclosure](../../EXISTING_WORK_DISCLOSURE.md). The original industrial source is preserved and is not a runtime dependency. Codex-assisted engineering does not create ownership rights over supplied references. [Third-party notices](../../THIRD_PARTY_NOTICES.md) and unresolved reference licensing must be reviewed before public publication. This release is prepared locally; no external publication is implied.

## Later integration evidence and on-demand LiDAR

The dated [receiving-side acceptance report](../../LIVE_INTEGRATION_ACCEPTANCE.md) records genuine health/raw scans and brief actual browser decoding after the earlier documentation checkpoint. Physical commissioning, privacy effectiveness and approved media routing remain separate requirements.

Raw LiDAR viewing now uses explicit robot-scoped browser sessions and short renewable leases. Merely opening a workspace reads lightweight health; it must not create a viewing lease or fetch raw scan bodies. The versioned publisher demand contract communicates first/last-viewer demand independently of local sensing and AI/navigation workloads. The existing raw-ingestion URL/schema is retained, with an intentional new active-viewer authorization precondition. Expired or absent demand must not be bypassed by the legacy route.

The plot's 5 m default is independent of packet content. Manual ranges 2, 5, 10 and 16 m preserve the sensor origin, equal axes and actual polar coordinates; out-of-view returns are clipped rather than rescaled or interpolated. Diagnostics distinguish physical scan frequency, downsampled receiver rate, browser refresh and source clock uncertainty. See [LiDAR handoff](../../CODEX1_LIDAR_ON_DEMAND.md), [machine-readable contract](../../LIDAR_VIEWING_CONTRACT.json) and [focused acceptance](../../LIDAR_UI_TEST_RESULTS.md). Receiving-side request denial does not prove that the Jetson has ceased transmitting; Codex 1 must implement and verify publisher demand handling.
