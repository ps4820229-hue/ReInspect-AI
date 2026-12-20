# Testing

The Jetson v2 results are in `docs/JETSON_INTEGRATION_V2_TEST_RESULTS.md`; browser data and screenshots are under `verification/jetson-v2/` and `screenshots/jetson-v2/`. The original submission results below remain historical evidence.

The final submission checks use temporary databases and a separate browser workspace. They do not send physical commands or alter genuine records. See [FINAL_WORKFLOW_TEST_RESULTS.md](FINAL_WORKFLOW_TEST_RESULTS.md) for the current measured results and [FINAL_UI_AUDIT.md](FINAL_UI_AUDIT.md) for browser coverage. Earlier audit reports document earlier checkpoints.

## Reproducible checks

After setup:

```bash
.venv/bin/python scripts/check-contract-freeze.py
npm run typecheck
npm run build
.venv/bin/python scripts/build-pwa.py
.venv/bin/python -m pytest tests -q
node --test tests/*.test.cjs tests/*.test.mjs
PYTHONPATH=integrations/camera-publisher .venv/bin/python -m unittest discover -s integrations/camera-publisher/tests -v
```

The last command skips the optional real WebRTC peer test when `aiortc` is absent. Install the isolated optional media environment from `integrations/camera-publisher/README.md` to run that test. It decodes frames from a generated software source, not a camera; it verifies shared acquisition and independent peer teardown without hardware.

## Important suites

| Suite | What it verifies |
| --- | --- |
| `test_final_ecosystem.py` | Full resident invitation/verification/approval, worker onboarding, complaint, assignment, work/evidence, materials approval, review/rework/closure and resident feedback across authenticated accounts. |
| `test_ecosystem_completion.py` | Administrator property configuration, building/floor/unit/equipment setup, membership ownership, shared access and notifications. |
| `test_mapping_lifecycle.py` | Save, immutable restore, metadata revisions, protected storage, scope restrictions and failed-write rollback. |
| `test_workflow_scheduling.py` | Repeated transportation trips, loading/receipt confirmation per trip, finite recurrence, revision pinning and pause/cancel boundaries. |
| `test_camera_access.py` | Authorized admin/manager viewing, resident/worker denial, privacy/revocation/expiry, signaling and protected evidence. |
| `test_admin_diagnostics.py` | Administrator read projection, property scope, membership revocation and other-role denial without changing manager permissions. |
| `test_deployment_utilities.py` | Origin restrictions, verified TLS, redirect refusal, private token files, local safety flags, database preservation and process ownership. |

Most API tests exercise FastAPI through TestClient with actual database transactions and separate role tokens; these are not assertions against a mock list of expected transitions. Tests intentionally label synthetic inputs and do not establish physical performance.

## Browser and installation acceptance

Use the integrated server for same-origin authentication and evidence, not a Vite server. Audit all four roles with an explicitly isolated runtime/port. Inspect phone, tablet and desktop widths, light/dark themes, and English/Tamil where supported. Keep fixtures and private screenshots containing tokens out of releases. The current screenshot set is under `screenshots/submission/`; the machine-readable layout results are under `verification/submission/`.

For a fresh extracted source package, run setup, provision a new empty workspace, start with `scripts/start-local.sh`, check all four URLs and shut down using the same selected runtime. A successful loopback startup does not validate remote TLS, ICE connectivity or Jetson commissioning. Never point workflow tests, reset helpers or test restore operations at a genuine database.

## Release checks

```bash
.venv/bin/python scripts/package-submission.py --dry-run
.venv/bin/python scripts/package-submission.py
.venv/bin/python scripts/verify-package.py ../ReInspect-GitHub-Ready.zip
```

The packager excludes private runtime directories, local environments, dependency caches and unrelated historical screenshots. It preserves current frontend builds for the extracted runnable distribution, all source/migrations, frozen contracts and per-file SHA-256 manifests. ZIP integrity and source portability are checked before reporting success. Review secrets and licensing before any separately authorized public publication; none is performed by these commands.
