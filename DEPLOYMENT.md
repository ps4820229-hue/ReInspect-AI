> Public export: addresses in this historical document are documentation examples, not connection configuration. Consult docs/release/RELEASE_VALIDATION.md for this release.

# ReInspect AI deployment

The supported submission deployment is one Python service serving the API and all four compiled React applications from the same origin. SQLite, evidence and saved map bundles remain on the laptop. The backend binds to `127.0.0.1`; no Jetson, camera, LiDAR, Arduino or motion service is started by these utilities. The application remains loopback-only. A separately managed loopback TLS proxy and source-restricted SSH forwarding account are now active for the approved Jetson; this is private API/signaling transport, not public application exposure. See `CODEX1_CONNECTION_REPLY.md` for the deployment receipt.

## First installation and daily startup

From the extracted project root on Linux, install Python 3.10+, Node.js 22 and npm. Then:

```bash
./scripts/setup.sh
.venv/bin/python scripts/init-workspace.py
./scripts/start-local.sh
```

Setup installs pinned dependencies, builds all four applications and verifies the frozen contracts. It does not seed or migrate an existing property database. The initializer prompts for a private manager password, creates an empty production property and applies migrations only to a **new** database. It refuses every existing database, including an empty or partially initialized file. No existing account is imported. Administrator provisioning is a separate explicit action:

```bash
export REINSPECT_WORKSPACE=production
export REINSPECT_RUNTIME="$PWD/.runtime-production"
export DATABASE_URL="sqlite:///$REINSPECT_RUNTIME/reinspect.db"
.venv/bin/python scripts/provision-admin.py --property-id property-workspace --username admin
```

Use the actual property ID if it was customized during initialization. Residents and workers join through the existing invitation, contact-verification and approval flows. No fixed password, user database or account token is shipped. Existing installed workspaces retain their existing credentials.

Subsequent starts require only `./scripts/start-local.sh`; shutdown is `./scripts/stop-local.sh`. `./scripts/start-local.sh check` verifies configuration, required Python modules, four built frontends, SQLite integrity, foreign keys and migration head without starting a stopped server. A running instance also receives backend and four-workspace HTTP checks. Startup checks the same routes before reporting success and refuses a port belonging to another service. Stop matches the selected runtime's PID, exact project backend, bind address and port before invoking the existing shutdown manager. It never stops unrelated services.

Default URLs:

| Workspace | Local URL |
|---|---|
| Administrator | http://127.0.0.1:8790/admin/ |
| Manager | http://127.0.0.1:8790/manager/ |
| Resident | http://127.0.0.1:8790/resident/ |
| Worker | http://127.0.0.1:8790/worker/ |

Copy `.env.example` to `.env` only if configuration changes are needed. Shell environment takes precedence. Runtime and frontend paths may be relative to the project; no original industrial project path is required. Keep `REINSPECT_WORKSPACE=production`, `REINSPECT_SIMULATOR=false`, `ROBOT_MODE=replay`, `PHYSICAL_DISPATCH_ENABLED=false`, `ALLOW_LIVE_CONNECTION=false` and `REINSPECT_HOST=127.0.0.1`. The new startup rejects other values. Set a different unprivileged `REINSPECT_PORT` for an isolated instance and use the **same** environment to stop it. Changing `REINSPECT_RUNTIME` without changing an explicitly configured `DATABASE_URL` does not select another database; always review both together.

Optional development fixtures remain available with `./scripts/setup.sh --with-development-fixtures` in this project's separate `.runtime` directory. This is an explicit development option, never the recommended property startup. The legacy `start-manager.sh` one-time authentication-copy bootstrap and developer startup scripts are preserved for compatibility; use the new initializer for a fresh submission installation.

## Prepared private HTTPS connection

`deployment/nginx.private.conf.in` is an **inactive template**, not an installed service configuration. It has unresolved placeholders intentionally. No firewall, DNS, router, VPN, systemd or nginx configuration is changed by setup or startup.

When a network administrator authorizes private deployment:

1. Establish a private LAN/VPN route between the Jetson and laptop; prefer a dedicated VPN address on the laptop. Do not forward a public router port or create a public tunnel.
2. Provision a certificate with a subject alternative name matching the chosen private hostname. Trust its issuing CA on the Jetson/browser. Keep private keys outside the repository and release archives with restricted permissions. Never disable certificate or hostname verification.
3. Copy the template to a private operator-managed file. Replace **all** placeholders with the exact private interface IP, hostname, authorized source CIDR, certificate paths and restricted log paths. Retain the loopback upstream; adjust `8790` only if the actual backend port differs.
4. Review the network allowlist and laptop firewall. The private listener must not bind `0.0.0.0` or `[::]`. Do not enable a separate HTTP listener. Restrict ingress to the intended Jetson/operator subnet.
5. Keep `FORWARDED_ALLOW_IPS=127.0.0.1`. The template overwrites forwarding headers and retains the requested Host including its HTTPS port, so the existing same-origin checks remain in effect. Do not use a wildcard proxy trust list or add permissive CORS.
6. Have the operator validate the completed nginx configuration with `nginx -t` before any separate activation. This environment has not activated or validated a real certificate-backed nginx instance.
7. Validate HTTPS and authentication from the Jetson using the utility below before enabling its separately maintained publisher. Connecting to the API does not commission hardware or authorize a video viewer.

The template supports existing WebSocket upgrades and bounds request size to 10 MiB. The camera evidence API retains its stricter existing per-image limit. HTTPS signaling does not relay WebRTC media: the currently frozen publisher has no default STUN/TURN service. A reachable private media route between Jetson and browser remains necessary. Do not advertise public ICE relays or change the camera contract to bypass this limitation.

Official reference configuration: [nginx proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html), [nginx TLS module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html), [Uvicorn proxy-header settings](https://www.uvicorn.org/settings/#http), [Python verified TLS contexts](https://docs.python.org/3/library/ssl.html#ssl.create_default_context).

## Dedicated integration identity and connection validation

Use the existing integration provisioning CLI against the selected property database; do not reuse an administrator or manager password on the Jetson:

```bash
export REINSPECT_WORKSPACE=production
export REINSPECT_RUNTIME="$PWD/.runtime-production"
export DATABASE_URL="sqlite:///$REINSPECT_RUNTIME/reinspect.db"
.venv/bin/python scripts/provision-integration.py \
  --property-id property-workspace --username jetson-publisher
```

The CLI prompts twice, requires a private service password, audits provisioning, refuses role conversion and writes no credentials file. To rotate an existing authorized integration identity use the same command with `--rotate-password`; it revokes that identity's existing sessions. Provisioning alone grants neither physical dispatch nor camera viewing. Configure the existing robot/publisher device binding and privacy policy separately through the administrator camera policy workflow.

The utility accepts a configured origin, permits HTTP only for loopback, verifies HTTPS certificates and hostnames, refuses redirects and prints no bearer token or authentication response body:

```bash
# Read-only connectivity check; no credential is needed.
.venv/bin/python scripts/validate-connection.py --origin http://127.0.0.1:8790

# On the Jetson after private HTTPS is independently approved/configured:
python3 scripts/validate-connection.py \
  --origin https://reinspect.private.example:8443 \
  --ca-file /private/operator/issuing-ca.crt \
  --login --require-auth --property-id property-workspace
```

Copy this dependency-free utility to the Jetson; it needs only Python 3.10+ and does not install services. `--login` prompts for the integration identity, verifies its role and property through the **existing** authentication API, then revokes the temporary diagnostics session in `finally`. A failed revocation is reported as a failure; rotate/revoke locally before proceeding. An operator-owned mode-600 token file can instead be supplied with `--token-file`; externally supplied tokens are not revoked. Tokens and passwords are never accepted as command-line arguments. Environment alternatives are `REINSPECT_BACKEND_ORIGIN`, `REINSPECT_CA_FILE` and `REINSPECT_INTEGRATION_TOKEN_FILE`. The utility does not automatically load the laptop's `.env`; export these variables or pass explicit non-secret options.

The default check performs only DNS and `GET /api/v1/health`. Authentication adds `GET /api/v1/auth/me`; interactive login/logout are the only optional writes. It sends no camera heartbeat, demand poll, frame, evidence, telemetry, map update or robot command. Reported HTTP round trip is a measurement of this diagnostic request, not navigation latency, frame latency or hardware health. HTTP 401 indicates invalid/expired credentials, 403 a role/application/origin denial, 429 a rate limit. TLS errors require checking the hostname, certificate validity and trusted CA; do not retry with verification disabled.

## Backup, upgrade and rollback

1. Preserve the current Git checkpoint or extracted release and dependency lockfiles. Record the selected runtime, database, map root, port and external certificate configuration in private operator notes.
2. Stop only the selected project service using the same environment and `./scripts/stop-local.sh`. Keep the complete runtime directory, evidence and map bundle tree together. If `REINSPECT_MAP_STORAGE` points elsewhere, back up that tree too.
3. With the service stopped, copy the database **and any SQLite WAL/SHM sidecars**, complete runtime and custom map root into an access-restricted backup outside the source/release folders. Alternatively use SQLite's supported backup API for a consistent database snapshot. Do not copy only a live main `.db` file.
4. Test the new source and migration on a disposable restored copy first; use `scripts/check-migration.py` and the documented workflow tests. Never test restore or migrations against the only genuine database.
5. With the selected environment still set and the service stopped, run `.venv/bin/python -m alembic -c backend/alembic.ini upgrade head`. Then run `./scripts/start-local.sh check` and `./scripts/start-local.sh`. Startup refuses an outdated or uninitialized schema instead of guessing a migration/identity merge.
6. To roll back, stop this service; retain the failed runtime separately; restore the **matching complete backup**, source revision, lockfiles and map/evidence storage into their original selected locations. Do not apply `alembic downgrade` to genuine records as a substitute for restoration. Start and verify all four workspaces and the administrator diagnostics page.

If a private proxy was enabled separately, disable only that operator-managed configuration and restore its prior version independently. Leave unrelated services/firewall rules unchanged. Nothing in this repository performs an external publish, activates network exposure or deploys a Jetson process.

## Optional Jetson tunnel transport (integration v2)

The alternate prepared arrangement keeps **both** the application (`8790`) and a separate TLS reverse proxy (`9443`) on application-laptop loopback. It does not activate a LAN HTTPS listener. `scripts/private-tls-proxy.py` forwards HTTP and authenticated WebSocket traffic to the existing backend without running duplicate application tasks. The TLS layer uses the established system TLS stack; it never disables certificate checks on clients.

```bash
# Once per new selected runtime; never overwrite an established CA silently.
.venv/bin/python scripts/manage-private-transport.py prepare
# The existing backend must already be running.
.venv/bin/python scripts/manage-private-transport.py start
.venv/bin/python scripts/manage-private-transport.py check
.venv/bin/python scripts/manage-private-transport.py stop
```

Private keys stay under the selected runtime's mode-700 `jetson-transport/` directory with mode-600 key permissions. Only its `ca.crt` is distributable trust material. Certificate rotation requires explicit operator handling and trust redistribution. No system trust store is modified. Proxy access logging is disabled, forwards are limited to the configured project-loopback backend, unexpected Host values are refused and forwarding headers are replaced. The service supports the explicit `localhost:9443` and tunneled `localhost:19443` origins (and their loopback IPv4 equivalents); other origins require a reviewed configuration change.

On this laptop, the dedicated `reinspect-tunnel` account is active with the supplied public key, source `192.0.2.55` and sole destination `127.0.0.1:9443`. Its root-owned key and complete Match policy were installed by the explicitly authorized `scripts/activate-jetson-tunnel.sh --apply`, after candidate and installed OpenSSH validation; the existing service was reloaded and host keys preserved. `MaxSessions 0` denies shell/subsystem sessions while permitting the restricted local forward. `deployment/sshd-jetson-tunnel.conf.in` is only a minimal reference; the activator emits the complete source/key-restricted policy. Other installations must review their actual key/address and activate explicitly. Setup and ordinary startup do not create an SSH account or change SSH policy. Never transfer the private key.

TLS/SSH forwarding carries API and signaling, not WebRTC UDP. A separately verified private media route or privately operated authenticated relay remains necessary. See CODEX1_CONNECTION_REPLY.md and the non-secret deployment receipt for the actual configured/untested state; templates alone are not a completed remote connection.
