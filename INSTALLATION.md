# Installation

For a browser-uploaded checkout, restore executable script permissions before following the commands below:

```bash
chmod +x scripts/*.sh desktop/*.sh desktop/reinspect
```

Use Linux, Python 3.10+ with pip/venv, Node.js 22 LTS with npm, and a current browser. The Python and npm lockfiles are included. Initial dependency installation needs registry access; routine operation needs no original ORBIT directory, ROS installation, GPU or robot driver.

## Fresh installation

Extract the complete source package into a writable directory and open a terminal there:

```bash
bash scripts/setup.sh
.venv/bin/python scripts/init-workspace.py
bash scripts/start-local.sh
```

Setup installs locked dependencies, checks the frozen contracts, typechecks and builds all four applications. It does not initialize operational storage by default. Initialization prompts privately for a new manager password and creates an empty property; it refuses an existing database. No password or operational fixture is shipped. Keep the password in your password manager.

Startup validates dependencies, configuration, SQLite integrity/foreign keys and migration head, then starts the integrated backend and checks all four application responses. It binds to loopback only and keeps physical operation disabled.

| Workspace | Default URL |
| --- | --- |
| Administrator | http://127.0.0.1:8790/admin/ |
| Manager | http://127.0.0.1:8790/manager/ |
| Resident | http://127.0.0.1:8790/resident/ |
| Worker | http://127.0.0.1:8790/worker/ |

Provision the administrator explicitly against the same property and storage. Check the CLI options before use:

```bash
.venv/bin/python scripts/provision-admin.py --help
```

The default new property ID is `property-workspace`. The administrator configures buildings, floors, maps and equipment; the manager invites residents and workers through their established onboarding flows. Initialization does not create these accounts or copy identities from another workspace.

```bash
bash scripts/start-local.sh check
bash scripts/stop-local.sh
```

Use the same environment/runtime/port for startup and shutdown. Shutdown only targets the matching project-owned process. Later starts require only `bash scripts/start-local.sh`.

## Existing installation

Preserve your database and private runtime files. **Do not run initialization over existing storage.** The default production runtime is `.runtime-production`; the earlier development runtime `.runtime` remains separate. Nothing is automatically merged. Existing credentials continue to work.

Before upgrading, stop the selected service, back up its database and evidence/map directories consistently, and follow the migration/rollback procedure in [DEPLOYMENT.md](DEPLOYMENT.md). Current migration head is `c126d2000015`. Startup refuses a database that needs migration rather than silently changing it.

## Configuration

Copy `.env.example` to a private `.env` when overrides are needed. Exported variables take precedence. The supported local utility defaults are production workspace, port 8790, replay adapter, simulator off, and physical/live flags false. Relative runtime/database paths resolve inside the extracted project. Keep runtime storage private and exclude it from source archives.

The one-command utility intentionally does not install dependencies or initialize identities during ordinary startup. An inactive private HTTPS configuration and a Jetson connection validator are described in [DEPLOYMENT.md](DEPLOYMENT.md) and [JETSON_CONNECTION_CHECKLIST.md](JETSON_CONNECTION_CHECKLIST.md). No external listener or camera publisher starts automatically.

## Verification and troubleshooting

```bash
.venv/bin/python scripts/check-contract-freeze.py
npm run typecheck
npm run build
.venv/bin/python -m pytest tests -q
```

If a frontend build is missing, rerun setup. A port conflict stops startup without terminating another process; choose an unused `REINSPECT_PORT`. Inspect the selected runtime's `server.log` for backend failures. Never delete an existing database to repair startup. Use one backend worker: scheduling and session cleanup are application tasks.

For optional isolated development fixtures only, setup accepts `--with-development-fixtures`; see `bash scripts/setup.sh --help` and the legacy development scripts. Keep such storage separate from production. The normal installation above contains no operational fixtures. Browser application-shell caching does not provide offline API transactions.

Optional WebRTC publisher media tests need separate dependencies described in [integrations/camera-publisher/README.md](integrations/camera-publisher/README.md). They do not acquire a USB camera. See [TESTING.md](TESTING.md) for the software/hardware verification boundary.
