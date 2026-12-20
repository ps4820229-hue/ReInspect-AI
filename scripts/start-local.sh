#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ ! -x "$ROOT/.venv/bin/python" ]]; then
  printf '%s\n' 'Run ./scripts/setup.sh to install dependencies and build the applications.' >&2
  exit 1
fi
exec "$ROOT/.venv/bin/python" "$ROOT/scripts/local.py" "$@"
