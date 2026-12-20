#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ ! -x "$ROOT/.venv/bin/python" ]]; then
  printf '%s\n' 'The project Python environment is missing. No process was changed.' >&2
  exit 1
fi
exec "$ROOT/.venv/bin/python" "$ROOT/scripts/local.py" stop
