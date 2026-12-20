> Current resident release: see `RESIDENT_DEPLOYMENT.md`, `RESIDENT_FEATURE_MATRIX.md`, `RESIDENT_TEST_RESULTS.md`, `RESIDENT_ONBOARDING.md`, `RESIDENT_UI_AUDIT.md`, `RESIDENT_NOTIFICATION_SYSTEM.md` and `RESIDENT_SECURITY_REVIEW.md`. The historical manager handoff below remains preserved. Worker and material-delivery extensions are the next authorised stages.

# ReInspect AI — ORBIT edition handoff

ReInspect is a working, independently runnable property inspection application with separate manager and resident frontends, a FastAPI backend, SQLAlchemy database models, two Alembic migrations, a durable virtual fleet simulator, offline fleet adapters and versioned camera-service contracts. The existing industrial application and all three supplied archives remain unchanged.

## Start on Linux

Extract the complete software ZIP and enter its `reinspect-ai` directory:

```bash
./scripts/setup.sh
./scripts/start-demo.sh
./scripts/demo-logins.sh
```

Open manager `http://127.0.0.1:8787/manager/`, resident `http://127.0.0.1:8787/resident/` and API reference `http://127.0.0.1:8787/api/v1/docs`. Setup generates local random credentials; none are distributed in the ZIP. Stop with `./scripts/stop-demo.sh`. See `INSTALLATION.md` for dependencies, virtual-environment fallback, developer builds, custom configuration and troubleshooting. Initial installation needs package-registry access or populated package caches; normal operation uses local bundled assets.

## Deliverables

| Artifact | Contents |
|---|---|
| `REINSPECT_ORBIT_EDITION.zip` | Complete source, built manager/resident apps, migrations, simulator/adapters, scripts, schemas, tests, screenshots and documentation |
| `REINSPECT_COMPLETE_SOFTWARE_V1.zip` | Byte-identical complete-software release for the original requested filename |
| `REINSPECT_SHARED_CONTRACT_V1.zip` | JSON Schemas, OpenAPI, WebSocket protocol, integration guides, non-secret fictional context and example publisher |

All paths used at runtime derive from the extracted project or explicit configuration. `node_modules`, virtual environments, private runtime databases/credentials, original industrial source archives and confidential maps are excluded. The illustrated floor plan, seeded identities and screenshot records are fictional demo material. The local development database was preserved throughout the redesign; release setup creates its own fresh database.

## Verified behavior

- 125 backend tests passed, covering authorization/isolation, ticket transitions, duplicate prevention, mission approval, simulator failures, evidence quality/provenance, restart persistence, migrations, settings and disabled physical dispatch.
- 12 resident draft/idempotency tests and 14 live-route geometry regressions passed: **151 automated tests** in total.
- Fresh copied-source installation passed 30 checks. Actual ZIP extraction verified 512 file hashes, completed fresh setup and passed 32 install/workflow/consistency checks plus all 26 Node tests. The final runtime/source/build files match that exercised install byte for byte.
- Browser QA covered 252 page/theme/viewport combinations. The final resident report `RQ-49A6F1` / ticket `TK-8A49AE` completed inspection, repair, STILL_PRESENT/reopening, second repair, RESOLVED, manager confirmation and resident feedback.
- TypeScript checking and both production builds passed. Screenshots and machine-readable results are under `screenshots/` and `verification/`.

Read `TEST_RESULTS.md`, `FUNCTIONAL_TEST_RESULTS.md`, `VISUAL_QA_REPORT.md` and `PORTABILITY_TEST.md` for evidence and scope. Use `DEMO_GUIDE.md` for the 17-step live demonstration. `scripts/package-release.py` produces both complete archives and a file checksum manifest; `scripts/verify-package.py` checks structure, private-file exclusions and runtime portability.

## Codex 1 integration

Send the shared contract ZIP to the camera-service developer. Start with `shared/contracts/CODEX1_HANDOFF.md` and `shared/contracts/integration-guide.md`. `inspection-event.schema.json` is the event authority; authenticate with the locally generated integration account, upload recorded evidence and publish an idempotent event to `/api/v1/observations`. Unknown measurements remain null. Original evidence, fresh capture provenance and quality gates govern verification; manager confirmation remains mandatory. `ai-integration/example-publisher.py --help` describes the loopback example.

The camera service and its model are developed separately. This application does not claim to run or validate that model. Cross-computer hosting, TLS/service authentication and physical-source commissioning remain separate deployment work.

## Hardware and scope

Physical dispatch/live fleet connections are unconditionally disabled. The supplied materials do not include a source-verifiable AcuNav runtime; the adapter decodes saved telemetry envelopes only. There is no hidden switch that enables motors, ROS or PLC communication. Cleaning tracks virtual checkpoint visits, not physical cleaned area. Read `KNOWN_LIMITATIONS.md`, `FLEET_INTEGRATION.md` and `HARDWARE_COMMISSIONING.md` before any later hardware integration.

Reference provenance and exact component reuse are recorded in `ORBIT_REFERENCE_ANALYSIS.md`, `UI_COMPONENT_REUSE.md`, `EXISTING_WORK_DISCLOSURE.md` and `THIRD_PARTY_NOTICES.md`. All three original archive hashes match their recorded baselines (`verification/reference-integrity.json`). No external publication or submission was performed.
