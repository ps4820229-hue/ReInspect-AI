# Production readiness

Current Jetson v2 update (20 December 2026): see `CODEX1_CONNECTION_REPLY.md` and `docs/JETSON_INTEGRATION_V2_TEST_RESULTS.md` for the deployed integration, restricted SSH/TLS, 576 backend checks, 20 encrypted-delivery checks and 318 browser cases. The report below records the preceding submission checkpoint.
## Current delivery status

The manager application runs locally at `http://127.0.0.1:8790/manager/`. The source includes the complete React manager frontend, preserved resident frontend, FastAPI backend, three database migrations, offline fleet adapter, simulator, shared AI interfaces and startup scripts. It is not a publicly deployed or commissioned robotics system.

The clean workspace is intended for manager setup and manually entered genuine records. It never imports the development business records. Backend availability is shown separately from fleet, robot, camera, AI, LiDAR, controller, navigation and battery states. Those hardware/service states stay disconnected until a real receiver is implemented and commissioned. Unknown values remain null/N/A.

## Startup on this computer

```bash
./scripts/start-manager.sh
```

Use the existing manager email/password. The script upgrades only `.runtime-production/reinspect.db`, copies the existing active manager identity/password hash once, and starts a separate process on port 8790. Subsequent runs preserve production records. `.runtime`, the resident app and industrial reference source are not dependencies outside this new project.

```bash
./scripts/stop-manager.sh
```

Port 8787 remains the preserved development service. Its resident application remains `http://127.0.0.1:8787/resident/`; the production manager service does not serve the resident application.

## Independent installation from the ZIP

Use Linux, Python 3.10+, Node.js 22 LTS/npm, venv, pip and an IANA timezone database. Install locked dependencies from the extracted project:

```bash
chmod +x scripts/*.sh
./scripts/setup.sh
./scripts/start-manager.sh
./scripts/demo-logins.sh
```

On a fresh installation, setup creates new random local demonstration credentials in private `.runtime/credentials.json`, plus development fixtures in `.runtime`. The manager bootstrap copies only the manager identity into `.runtime-production`; fixtures and resident accounts stay separate. No default password or private runtime is included in the ZIP. Change the initial local password through Account security before operational use. The first dependency installation needs registry access. No ROS, GPU, camera, original industrial checkout or original absolute path is required.

On an existing installation, build just the manager with `npm run build --workspace manager-app` to preserve resident built assets. `setup.sh` intentionally builds both applications only as the complete fresh-install workflow.

## Before operational or remote deployment

- Confirm Codex 1's actual deployed model/classes and evidence/calibration semantics; implement authenticated model registration and production ingestion. The current production endpoint returns 403 for physical/simulated events and 409 for recorded events pending commissioning.
- Implement and authorise a read-only fleet/robot/service health receiver with genuine timestamps, measured telemetry, stale handling and map-revision checks. Saving a service URL never opens a connection.
- Supply the actual occupancy map, floor hierarchy, surveyed checkpoints, restricted zones, charging position and approved hardware photo. Inventory architecture is a declared project specification, not verified installed hardware.
- Keep physical dispatch disabled. Commissioning motion is separate work requiring explicit authorisation, transport implementation and hardware validation.
- Configure TLS/reverse proxy, managed secrets/service identities, backup/restore drills, monitoring, log retention, deployment configuration and operational access review before any remote exposure. Current scripts intentionally bind to loopback only.
- Add invitation delivery/acceptance, equipment-maintenance logs, technician self-service/actor provenance and automatic retention if required. Current pending invites and retention policies do not perform those actions.
- Complete native browser zoom verification at 80/100/125/150% in a browser with supported zoom control. Effective CSS viewport checks pass; they are not a substitute for native browser zoom.

All available automated suites and the recorded browser workflows passed. Test limitations and partial features are explicit in the feature matrix and test report. No claim of real model accuracy, robot uptime, cleaning coverage, live navigation, production inference or hardware reliability is made.

Independent extraction/install/build/start verification passed on this computer; see `verification/manager-production-portable-install.json`. Temporary test services were stopped. The normal manager remains on port 8790.
