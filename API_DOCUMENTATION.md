# API documentation

Base path: `/api/v1`. All four workspaces use the same FastAPI service and property-scoped records. The frozen integration snapshot is [shared/contracts/openapi.json](shared/contracts/openapi.json). The running service exposes its current OpenAPI at `/api/v1/openapi.json`. Historical route inventories may cover earlier releases; use these contracts and current route definitions for implementation.

## Compatibility freeze

Checkpoint `d3b9d4a` fixes the existing shared contracts, Jetson publisher modules, camera API and authentication interface. `scripts/check-contract-freeze.py` verifies 42 file hashes and five authentication definitions. Do not regenerate the frozen exports as part of setup. The new read-only administrator diagnostics projection is additive and documented separately in [docs/ADMIN_DIAGNOSTICS_API.md](docs/ADMIN_DIAGNOSTICS_API.md); it is intentionally absent from the frozen snapshot.

## Authentication and authorization

The existing `POST /auth/login` accepts `{email,password}`; the email field also supports the established username/mobile identity lookup. The response includes the opaque token and user plus the existing HttpOnly same-site cookie. API clients use `Authorization: Bearer <token>`. Never place tokens in URLs. Authentication, account activity, property membership, role and record ownership are enforced by the backend.

Roles are administrator (`admin`), manager, resident, worker and integration. A login alone does not grant every property or every integration endpoint. Invitations, contact verification and manager approval remain separate onboarding gates. Residents access their own requests; workers access assigned work and their permitted supplies; managers operate their properties; administrators configure authorized properties. A dedicated integration identity is provisioned locally rather than sharing a human account.

Existing endpoints include `/auth/me`, `/auth/logout`, `/auth/preferences`, `/auth/sessions`, `/auth/sessions/revoke-others` and `/auth/password`. Password changes require the current password, confirmation and the existing length policy. No authentication request/response or session semantics changed in this release.

## Functional areas

| Area | Source and behavior |
| --- | --- |
| Administrator | `/admin/*`: property/building/floor/unit/equipment setup, access, immutable map revisions, stations, workflows and settings. Administrator-only diagnostics reads stored health; it does not probe hardware. |
| Manager | `/manager/*`, scoped robots, missions, complaints, tickets, verification, users, reports and property configuration. Mission intents and approval records do not enable physical dispatch. |
| Resident | Own complaint submission, evidence, status/history, feedback, review requests, apartment completion and notifications. |
| Worker | `/worker/*`: assigned task acceptance/progress, repair evidence, materials/supplies and work history. |
| Delivery and scheduling | Existing material delivery state machine; bounded workflow schedules pin map revisions and generate review requests. No transport movement is executed. |
| Mapping | Offline PGM/YAML import, storage, draft edits, save/export/archive/restore and immutable publication. Configuration is separate from live localization/mapping. |
| AI inspection | Existing inspection events, evidence correlation, replay boundaries and manager review. Physical-source acceptance remains gated pending commissioning. |
| Live camera | Authenticated status/session/signaling/evidence APIs described in the unchanged [CAMERA_API_SPECIFICATION.md](CAMERA_API_SPECIFICATION.md). Viewing is opt-in and policy/grant scoped. Residents/workers are denied. |
| Telemetry | Existing device-health contracts, freshness/provenance and integration identity scopes. Missing measurements remain null/unavailable. |
| Notifications | Owner-only listing, read actions and application invalidation. |

Detailed integration documents include [CODEX1_ECOSYSTEM_HANDOFF.md](CODEX1_ECOSYSTEM_HANDOFF.md), [JETSON_CAMERA_STREAM_CONTRACT.md](JETSON_CAMERA_STREAM_CONTRACT.md), [MAP_STORAGE_AND_VERSIONING.md](MAP_STORAGE_AND_VERSIONING.md), [RECURRING_MISSION_ENGINE.md](RECURRING_MISSION_ENGINE.md) and [MATERIAL_TRANSPORTATION.md](MATERIAL_TRANSPORTATION.md).

## Evidence, revisions and errors

Evidence is uploaded to protected storage and retrieved through authorized endpoints, never an unauthenticated runtime directory. General evidence and live-camera capture have different limits and policies; use their individual schemas. No arbitrary remote evidence URL is fetched. The inspection event schema is `shared/contracts/inspection-event.schema.json`; event retries are idempotent only when content is unchanged. Unknown confidence, distance, pose and timestamps must not be invented.

State transitions use their existing status/revision requirements. A stale revision or invalid correlation produces a conflict: refresh the record and let the user reconsider rather than blindly retrying. Common errors are 401 for invalid authentication, 403 for forbidden access, 404 for absent/inaccessible records, 409 for state conflicts, 413 for oversized content and 422 for invalid input. Do not infer authorization from a hidden frontend button.

## WebSocket and video

The application invalidation socket is `/api/v1/ws`; send the existing token message after connection, never in the URL. Unexpected origins are rejected. Fetch REST state after reconnect because invalidations are best effort, not a replay log. Camera signaling and WebRTC are a separate bounded flow; opening a dashboard does not start video. See the unchanged camera contract for leases, privacy revision checks, no-audio requirements and teardown behavior.
