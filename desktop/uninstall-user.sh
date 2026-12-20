#!/usr/bin/env bash
set -euo pipefail
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
rm -f -- "$DATA/applications/reinspect.desktop" "$DATA/icons/hicolor/scalable/apps/reinspect.svg"
printf '%s\n' 'User launcher removed. Workspace, accounts, backups and integrations were retained in XDG user storage.'
