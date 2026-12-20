# Resident deployment

The resident frontend, manager extension and backend run from this repository; no original industrial project or absolute source path is required.

## Dependencies

Python 3.10+, Node.js 20+ with npm, and the packages pinned in `backend/requirements-lock.txt` and `package-lock.json`. Added resident dependencies: `qrcode==8.2`, `jsqr==1.4.0`, and `@fontsource/noto-sans-tamil==5.2.7`. Pillow already provides validated photograph processing. Fonts and the QR decoder are bundled locally.

```bash
./scripts/setup.sh
./scripts/start-manager.sh
```

Production manager: <http://127.0.0.1:8790/manager/>

Production resident: <http://127.0.0.1:8790/resident/>

The clean production workspace is `.runtime-production`. Its existing manager sign-in is retained. No generated residents, repair history or robot records are inserted. Configure the property/building/floor/unit from the manager, then issue resident invitations. Existing development accounts remain available on the separate development service:

```bash
./scripts/start-demo.sh
```

Development resident: <http://127.0.0.1:8787/resident/>. This database contains explicitly synthetic demonstration data. Do not treat it as production operations. Local generated credentials are stored privately in `.runtime/credentials.json` and excluded from release archives.

## Migration

Stop the project-owned service and make a consistent SQLite backup (use SQLite's backup API, including any WAL contents). Run:

```bash
.venv/bin/python -m alembic -c backend/alembic.ini upgrade head
```

Revision `c126d1900004` extends memberships, residents, complaints, notifications and non-navigable private-unit checkpoints and adds invitation/contact-challenge/message/announcement tables. Existing memberships default to active and existing password hashes remain unchanged. SQLite table rebuilding temporarily disables foreign keys only on the migration connection, then runs `PRAGMA foreign_key_check`; normal application connections enforce foreign keys. Restore the consistent pre-upgrade backup to roll back rather than destructively dropping history. `start-manager.sh` and the normal management script apply pending migrations automatically.

Set `REINSPECT_WORKSPACE=production`, `REINSPECT_SIMULATOR=false`, `ROBOT_MODE=replay`, `PHYSICAL_DISPATCH_ENABLED=false` and `ALLOW_LIVE_CONNECTION=false`. The supplied production startup script sets these values. The build refuses physical-execution flags.

See `RESIDENT_ONBOARDING.md` for real SMTP configuration, manual contact verification and provider limitations. No external service is required for in-app requests, approvals, photographs, messages and notifications.

## PWA

The manifest supplies 192px/512px icons, standalone display and `/resident/` scope. `scripts/build-pwa.py` hashes the asset bundle and generates an app-shell-only service worker. Rebuild after frontend changes:

```bash
npm run typecheck
npm run build
.venv/bin/python scripts/build-pwa.py
```

Browser installation requires a supported secure context (localhost is permitted). When no install prompt is offered, Profile provides browser-menu instructions. Actual Android/iOS installation, software keyboards and camera permission flows need target-device acceptance testing; browser viewport tests do not replace that commissioning.
