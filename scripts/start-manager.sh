#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
export REINSPECT_WORKSPACE=production
export REINSPECT_RUNTIME="$ROOT/.runtime-production"
export DATABASE_URL="sqlite:///$REINSPECT_RUNTIME/reinspect.db"
export REINSPECT_SIMULATOR=false
export ROBOT_MODE=replay
export PHYSICAL_DISPATCH_ENABLED=false ALLOW_LIVE_CONNECTION=false
export REINSPECT_PORT="${REINSPECT_PORT:-8790}"
cd "$ROOT"
.venv/bin/python -m alembic -c backend/alembic.ini upgrade head
PYTHONPATH=backend .venv/bin/python -m app.bootstrap_production --source-runtime "$ROOT/.runtime"
exec .venv/bin/python scripts/manage.py start
