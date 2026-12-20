#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
WITH_FIXTURES=false
if [[ "${1:-}" == '--with-development-fixtures' && "$#" == 1 ]]; then
  WITH_FIXTURES=true
elif [[ "$#" != 0 ]]; then
  printf '%s\n' 'Usage: ./scripts/setup.sh [--with-development-fixtures]' >&2
  exit 1
fi
command -v python3 >/dev/null
command -v npm >/dev/null
if [[ ! -x .venv/bin/python ]] || ! .venv/bin/python -m pip --version >/dev/null 2>&1; then
  if ! python3 -m venv .venv; then
    python3 -m venv --without-pip .venv
    SITE="$(.venv/bin/python -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')"
    python3 -m pip install --target "$SITE" pip==25.1.1
  fi
fi
.venv/bin/python -m pip install -r backend/requirements-lock.txt
npm ci --no-audit --no-fund
.venv/bin/python scripts/build-assets.py
npm run typecheck
npm run build
.venv/bin/python scripts/build-pwa.py
.venv/bin/python scripts/check-contract-freeze.py
if [[ "$WITH_FIXTURES" == true ]]; then
  # Explicit isolated development storage only; never target a selected property DB.
  export REINSPECT_WORKSPACE=development REINSPECT_RUNTIME="$ROOT/.runtime"
  export DATABASE_URL="sqlite:///$ROOT/.runtime/reinspect.db"
  .venv/bin/python -m alembic -c backend/alembic.ini upgrade head
  PYTHONPATH=backend .venv/bin/python -c 'from app.db import SessionLocal; from app.seed import seed; db=SessionLocal(); seed(db); db.close()'
  printf '\nDevelopment fixtures prepared separately in .runtime. Private generated credentials remain outside source.\n'
fi
printf '\nSetup complete. Existing databases and integration contracts retained.\nFresh workspace: .venv/bin/python scripts/init-workspace.py\nExisting workspace: ./scripts/start-local.sh\n'
