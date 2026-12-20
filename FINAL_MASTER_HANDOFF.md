# ReInspect current source handoff

Current Jetson v2 update (20 December 2026): see `CODEX1_CONNECTION_REPLY.md` and `docs/JETSON_INTEGRATION_V2_TEST_RESULTS.md` for the deployed integration, restricted SSH/TLS, 576 backend checks, 20 encrypted-delivery checks and 318 browser cases. The report below records the preceding submission checkpoint.
Continue this application in its existing project directory. All earlier manager, resident, worker, delivery, simulator, fleet-adapter and AI integration work is retained. The administrator workspace is now implemented; see `ADMIN_IMPLEMENTATION.md`, `ADMIN_TEST_RESULTS.md` and `CODEX1_MAPPING_HANDOFF.md`.

## Run locally

The primary integrated service is `http://127.0.0.1:8790`: Administrator `/admin/`, Maps `/admin/maps`, Manager `/manager/`, Resident `/resident/`, Worker `/worker/`. All four share the same selected primary database and backend. The older development service on8787 retains separate existing records and is never merged. The admin, manager, resident and worker local usernames follow their role names. Local passwords were configured by the user's explicit request and remain private runtime configuration, excluded from source and startup defaults.

For a new extraction, use `scripts/setup.sh`, then `scripts/start-manager.sh` once to bootstrap clean property storage. Later use `scripts/start-reinspect.sh`; stop with `scripts/stop-manager.sh`. Provision the separate administrator using `scripts/provision-admin.py` and the existing property ID, as documented in README/INSTALLATION. Dependency locks and all migrations through `c126d1900010` are included. No original project path, robot stack, GPU, database daemon or downloaded inference model is required.

## Verified software

The complete backend suite passes306 tests;36 JavaScript tests, TypeScript and four production frontend builds pass. Administrator acceptance includes57 integrated HTTP/asset checks and80 responsive layout cases with actual browser import, station editing, refresh, publication, exact-revision workflow validation, keyboard tabs and independent settings saves. Prior manager392/resident280 layout cases are preserved, and the final worker audit contains392 cases. Check the role-specific reports and sanitized `verification/` evidence for exact scope; these counts are not a claim that every possible control or third-party service has been exhaustively certified.

Both actual existing workspaces were backed up privately, migrated, compared and restarted. Historical records and identifiers remain; newly created unverified resident/worker accounts correctly move to pending_contact. Add genuine contact details and complete independent verification/approval in the manager application; the software does not invent proof. No imported synthetic QA maps or fixture accounts were inserted into the primary property database; its administrator can begin with New floor and Import floor.

## Source delivery

`ReInspect-source.zip` is the current clean independently runnable source artifact, including uncommitted working-tree implementation, all four frontends/builds, backend, migrations, simulator, offline adapter, AI contracts, startup scripts, tests and documentation. It excludes private runtimes, passwords, records, raw property maps, evidence, node_modules, virtual environments, industrial source and firmware. The supplied reusable geometry is included with provenance; no source release is uploaded remotely.

The release verifier checks structure, required source/builds/fonts/contracts, absolute machine-path independence and prohibited files; the package writer includes a per-file SHA-256 manifest. A fresh extraction is installed and started separately; its result is recorded in `verification/admin/fresh-extraction.json`. External `.sha256` files identify the final ZIP; no self-referential archive hash is embedded here.

## Remaining deployment boundaries

Physical robot operation and live connections stay disabled. Administrator connection/session-duration/fleet-default/retention fields labelled policy records do not silently enable deployment behavior. Global billing, impersonation and tenant-wide superadministration are absent. Native125/150/200% browser zoom could not be driven by the preview and remains unverified;200% map-canvas zoom passed. Physical devices, SLAM, localization, material transport, SMTP/SMS providers and the separately developed camera service require later authenticated integration and commissioning. Read-only map/scan/pose schemas are interfaces for that work, not evidence of a connected device.


## Fresh-extraction result

The generated source ZIP was extracted into a new temporary directory, installed with a new virtual environment and `npm ci`, typechecked and rebuilt all four frontends, upgraded to migration0010 and bootstrapped separate clean storage. It started on port8798, provisioned an explicit isolated administrator, and passed32HTTP/asset/publication checks and41focused regression tests. No original runtime records, dependency directories or absolute original-project paths were used. The test service was stopped after verification. The final ZIP adds this evidence and the final documentation; application source/build hashes were compared against the exercised extraction.

## Ecosystem integration edition —20December2026

This section supersedes older administrator-only completion counts. Current migration0012 preserves both existing workspaces. The full backend run passed367tests; JavaScript49; four-app typecheck/build passed; responsive browser312cases passed in both themes, with English/Tamil resident/worker views. The primary local service remains8790 and all four role logins retain their explicitly configured local credentials. No default password or private records are shipped.

New functionality: isolated operator workspace; map revision storage/export/restore/restricted zones and disconnected mapping sessions; shared finite property-timezone schedules; repeated/multi-stop material transportation with distinct confirmations; independent worker replenishment/unused returns; guided delivery setup; resident apartment completion; manager/admin operational inbox deletion and undo.

Read `COMPLETE_FEATURE_MATRIX.md`, `CROSS_DASHBOARD_AUDIT.md`, `MISSING_FUNCTIONS.md`, `END_TO_END_TEST_RESULTS.md`, `FINAL_REMAINING_ISSUES.md`, and `CODEX1_ECOSYSTEM_HANDOFF.md`. Hardware acquisition/control integration and native browser zoom remain explicitly unverified/restricted. The original industrial references remain unchanged.
