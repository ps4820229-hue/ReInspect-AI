#!/usr/bin/env bash
# Start all four applications against one explicitly selected local workspace.
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
export REINSPECT_WORKSPACE=production
export REINSPECT_RUNTIME="${REINSPECT_RUNTIME:-$ROOT/.runtime-production}"
export DATABASE_URL="${DATABASE_URL:-sqlite:///$REINSPECT_RUNTIME/reinspect.db}"
export REINSPECT_PORT="${REINSPECT_PORT:-8790}"
export REINSPECT_HOST=127.0.0.1
export REINSPECT_SIMULATOR=false ROBOT_MODE=replay
export PHYSICAL_DISPATCH_ENABLED=false ALLOW_LIVE_CONNECTION=false
if [[ ! -x "$ROOT/.venv/bin/python" ]]; then
  printf '%s\n' 'Install the documented dependencies with scripts/setup.sh before starting.' >&2
  exit 1
fi
if [[ "$DATABASE_URL" == "sqlite:///$REINSPECT_RUNTIME/reinspect.db" && ! -f "$REINSPECT_RUNTIME/reinspect.db" ]]; then
  printf '%s\n' 'The selected property database does not exist. Provision it using the documented bootstrap; this script will not copy or merge another database.' >&2
  exit 1
fi
exec "$ROOT/.venv/bin/python" "$ROOT/scripts/manage.py" start
