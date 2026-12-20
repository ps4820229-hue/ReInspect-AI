# Backend verification — ORBIT edition

The existing backend was retained. The baseline suite passed all 90 tests before the settings additions. The final unified run on 19 December 2026 passed **125 tests in 45.59 seconds**, with no failures or errors and one dependency deprecation warning. The suite covers application workflows, authorization, persistence, geometry, contracts and property/account settings. Machine-readable results are stored in `docs/backend-pytest-results.xml`; `docs/BACKEND_API_INVENTORY.json` inventories 50 HTTP API operations. The WebSocket protocol is documented separately in `shared/contracts/websocket-events.json`.

## Reproduce

After `./scripts/setup.sh`, run from the extracted project directory:

```bash
.venv/bin/python scripts/export-contracts.py
.venv/bin/python -m pytest tests -q --junitxml=docs/backend-pytest-results.xml
```

Tests use temporary SQLite databases and generated temporary credentials. The simulator's background task is disabled for deterministic testing; explicit ticks move only virtual robots. No physical AMR, ROS node or robot network connection is used.

## Verified behavior

- The resident report → manager approval → simulated inspection → assignment → repair → failed verification → reopening → fresh verification → explicit manager closure workflow persists tickets, evidence, history and resident notifications.
- Residents cannot list operational records, create/approve/cancel missions, access another resident's request/evidence, reset the demo or change property settings. Mission creation remains a separate manager action after a complaint.
- Unavailable cameras, poor/missing visibility, unknown calibration, missing confidence, unmatched viewpoints, reused image content, experimental detection categories and changed capture provenance do not support automatic resolution. A manager confirms every supported closure.
- Integration-only event ingestion validates map revision, robot/checkpoint/property correlation, timestamps and evidence provenance. Identical event retries are idempotent; changed content with the same event ID conflicts. Unknown measurements remain null.
- REST robot, mission and verification outputs validate against the shared Pydantic/JSON Schema contracts. The exported schemas match the runtime models. The shared ZIP contains the fictional integration context and portable publisher, and no credentials.
- WebSocket authentication is the first JSON message containing an opaque login token, within five seconds. Resident notifications omit fleet telemetry. Reconnect clients must fetch durable REST state.
- Alembic migration from an empty database and a separate-process persistence check pass. Property settings also survive a separate process opening the same database.
- Property settings validate IANA time zones and wall-clock times. Each section saves atomically without overwriting the others. Saved default priority applies to new resident and AI-created issues. Cleaning schedules use the property's saved time zone, produce approval intents once per local day, and respect disabled cleaning capability.
- Session lists expose no token hashes. Revoking other sessions preserves the current token and other users. Password changes require the current password, matching new confirmation and at least 12 characters, and revoke other sessions.
- Replay adapters reject live connection/dispatch calls. Startup rejects physical-dispatch and live-connection flags. Replay data cannot admit a simulated mission until simulation is restored.
- CSV and PDF exports contain actual scoped records. Reset requires its explicit confirmation string. Untrusted cross-origin writes are rejected.

## Persisted settings contracts

`GET /api/v1/properties/{id}/settings` returns grouped `property`, `inspection` and `storage` data. Manager-only `PUT` accepts one section and its complete `values` object:

| Section | Fields |
| --- | --- |
| `property` | `name`, `address`, `property_type`, `time_zone`, `working_hours_start`, `working_hours_end` |
| `inspection` | `default_priority`: `low`, `normal`, `high` or `urgent` |
| `storage` | `evidence_retention_days`: 1–3650; `maintenance_retention_days`: 30–3650 |

Verification and insufficient-evidence human review are mandatory. They are returned as true and cannot be disabled through settings. Working hours are stored property planning information; they do not automatically dispatch or cancel missions. Retention values are saved policy records: this release performs no automated evidence/maintenance deletion. The UI must communicate that distinction.

Account endpoints are `GET /api/v1/auth/sessions`, `POST /api/v1/auth/sessions/revoke-others`, and `PUT /api/v1/auth/password` with `current_password`, `new_password`, `confirm_password`. Diagnostics at `GET /api/v1/manager/system-status` report actual received-event counts, evidence byte totals and explicit unavailable backup/live-service states.

## Limits of this evidence

These tests verify the local simulation application, not a deployed physical fleet or the independently developed AI camera model. No camera model quality, physical cleaning coverage, physical localization accuracy or production capacity claim follows from these results. Retention enforcement and application-managed backups are not implemented. There is one dependency deprecation warning from Starlette's use of AnyIO's old `BlockingPortal` alias; it does not affect the passing assertions. Browser visual review is documented by the frontend team separately.
