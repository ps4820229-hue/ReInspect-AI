# Independent portability test

**Result: PASS — 30 checks passed.**

A fresh source copy was installed and run in a randomly named temporary directory with a `reinspect-ai/` root folder. The copy used the exact file selection returned by `scripts/package-release.py collect_files()`. Dependencies, virtual environments, existing runtime data, private credentials, extracted references and ZIP archives were excluded from the staged input.

The staged input contained **233 files** (10,857,206 bytes). Testing used **Python 3.10.12, Node v22.23.3, npm 10.9.9**, on Linux x86_64.

## Installation and startup

`./scripts/setup.sh` completed with exit code 0 using a fresh virtual environment and `npm ci`. It installed locked Python dependencies, generated local assets, typechecked TypeScript, built both applications, built the resident PWA shell, applied database migrations, generated new local credentials and regenerated shared API schemas.

The copied startup script launched only the copied application on loopback port **8793**, with simulation mode selected and both physical-dispatch and live-connection flags disabled. Backend imports, database runtime and installed npm dependencies were confirmed to resolve within the staged copy. The original application on port **8787** remained healthy throughout restart and final shutdown checks.

## Actual smoke checks

| Check | Result |
|---|---|
| local simulation health | PASS |
| manager built index and asset references | PASS |
| manager built JavaScript HTTP delivery | PASS |
| manager bundled fonts HTTP delivery | PASS |
| resident built index and asset references | PASS |
| resident built JavaScript HTTP delivery | PASS |
| resident bundled fonts HTTP delivery | PASS |
| resident PWA manifest | PASS |
| regenerated inspection event schema | PASS |
| OpenAPI HTTP delivery | PASS |
| fresh generated credentials for all roles | PASS |
| resident complaint visible to manager | PASS |
| resident privacy | PASS |
| resident cannot dispatch mission | PASS (HTTP 403) |
| manager mission requires approval | PASS |
| manager approval queues simulation | PASS |
| simulated inspection completes | PASS (COMPLETED) |
| simulation creates observation | PASS |
| migrated SQLite persists complaint | PASS (682c20170544) |
| copied stop script succeeds | PASS |
| copied service stops on its own port | PASS |
| copied start script restarts service | PASS |
| complaint persists after copied service restart | PASS |
| completed mission persists after copied service restart | PASS |
| final copied server shutdown | PASS |
| original service remains available | PASS |
| source import root is copy | PASS |
| runtime is copy | PASS |
| backend module is copy | PASS |
| npm dependencies installed inside copy | PASS |

## Workflow evidence

A newly generated resident account submitted a corridor-obstruction complaint. The copied manager snapshot received it, and a second resident could not see it. Resident mission creation returned HTTP 403. The manager created a predefined inspection intent, observed its pending-approval state, explicitly approved it and received a completed simulated inspection with an observation. The complaint and completed mission remained present after stopping and restarting the copied service.

The copied stop script shut down only its own server at the end. The temporary test database and credentials were kept outside the deliverable and were not copied back into the source project.

## Reproduction

1. Stage or extract the delivered source into a new directory without `.venv`, `node_modules` or `.runtime`.
2. Run `./scripts/setup.sh` from the extracted `reinspect-ai/` directory.
3. Run `REINSPECT_PORT=8793 ./scripts/start-demo.sh` with physical dispatch and live connections disabled.
4. Open `/manager/`, `/resident/` and `/api/v1/docs` on that local port; use newly generated `.runtime/credentials.json` accounts.
5. Submit a resident complaint, verify manager receipt, and approve a simulated inspection as a manager.
6. Stop and restart with the copied scripts to confirm persistence, then stop the copied service.

## Scope and limitations

This first phase validates the release-selected source independently of the original project directory. The subsequent actual ZIP extraction/install phase is recorded below; archive structure is checked with `scripts/verify-package.py`. Dependency caches and configured package indexes were available, so an entirely offline install is not claimed. This smoke run verifies served frontend assets and the API workflow; browser layout and interaction review is documented in the visual QA report.

Machine-readable, sanitized results and staged-source hashes are recorded in `verification/portable-install.json`. No private temporary runtime location, generated password or session token is included.


## Actual release ZIP extraction and install

**PASS: 512 archived file digests verified; 26 Node regressions passed; 32 install, workflow and consistency checks passed.**

The concrete `REINSPECT_ORBIT_EDITION.zip` was validated, checked against every entry in its `RELEASE_MANIFEST.json`, and extracted into a fresh random temporary directory. All 512 recorded byte counts and SHA-256 digests matched. There were 513 ZIP entries including the manifest, no unsafe paths and no symlinks. The original candidate archive SHA-256 was `42c9f374747c5e67685ad9d0e1c46ffbfe262229aead3179001d7cba8e55d2ff`.

A fresh `./scripts/setup.sh` completed successfully from the extracted copy. This installed a new Python environment and npm dependency tree, passed TypeScript checks, rebuilt both frontends and the resident PWA, applied migrations, generated new local accounts and exported schemas. All 26 map/resident-draft Node regression tests passed with no failures or skips.

The extracted application ran on local port 8793 with physical dispatch and live connections disabled. Both built applications, local fonts, the PWA manifest and schemas were served successfully. Resident complaint creation, manager receipt, resident privacy, forbidden resident mission creation (HTTP 403), explicit manager mission approval, completed simulated inspection and observation creation passed. Complaint and completed-mission records survived a copied-service restart. The copied server was stopped at completion, and the original service on 8787 stayed healthy.

### Packaging issue found and corrected

The extraction test caught a stale prebuilt resident bundle: the archived source already contained the shared modal focus-trap correction, while the resident `dist` bundle predated that change. Fresh installation rebuilt the correct bundle as `index-BTPAi3_u.js`. Both release frontends and the resident PWA shell were then rebuilt from the frozen source. Every manager and resident `dist` file now matches the exercised fresh install byte for byte, including asset names, entry HTML and the service worker. No application source change was required.

112 source/dependency/contract files remained identical to the candidate manifest after setup. All 141 current runtime/source/build files match the independently installed copy. The regenerated standalone contract ZIP has different container timestamps but identical member payloads. `verification/archive-install.json` contains the exact tested runtime/source/build hashes for comparison with the final repack.

The final archive is repacked to include these reports, final screenshots and corrected prebuilt artifacts, so its archive-level digest will differ from the candidate above. Final package validation and runtime/source/build hash comparison must pass after that repack. The 125 existing backend tests were not redundantly rerun during this installation smoke; their separate results remain in the functional test report.
