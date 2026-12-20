#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
export REINSPECT_RUNTIME="$ROOT/.runtime-production" REINSPECT_PORT="${REINSPECT_PORT:-8790}"
exec "$ROOT/.venv/bin/python" "$ROOT/scripts/manage.py" stop
