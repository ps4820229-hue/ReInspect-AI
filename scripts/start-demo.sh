#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ ! -x "$ROOT/.venv/bin/python" ]]; then printf 'Run ./scripts/setup.sh first.\n'; exit 1; fi
exec "$ROOT/.venv/bin/python" "$ROOT/scripts/manage.py" start
