#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ ! -f "$ROOT/.runtime/credentials.json" ]]; then printf 'Run setup first.\n'; exit 1; fi
cat "$ROOT/.runtime/credentials.json"
