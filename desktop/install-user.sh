#!/usr/bin/env bash
# Install application-menu and optional desktop entries for this extracted source.
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
export REINSPECT_INSTALL_ROOT="$ROOT"
if [[ "$#" -gt 0 ]]; then
  if [[ "$#" -ne 2 || "$1" != "--deployment-profile" ]]; then
    echo "Usage: install-user.sh [--deployment-profile /private/profile.json]" >&2
    exit 2
  fi
  export REINSPECT_INSTALL_DEPLOYMENT_PROFILE="$2"
fi
python3 - <<'PY'
import os
from pathlib import Path
root = Path(os.environ['REINSPECT_INSTALL_ROOT'])
data = Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local/share'))
applications = data / 'applications'
icons = data / 'icons/hicolor/scalable/apps'
applications.mkdir(parents=True, exist_ok=True)
icons.mkdir(parents=True, exist_ok=True)
(icons / 'reinspect.svg').write_bytes((root / 'desktop/assets/reinspect.svg').read_bytes())
# Desktop Entry quoting handles spaces and all reserved Exec characters.
def quoted(value):
    return '"' + str(value).replace('\\', '\\\\').replace('"', '\\"').replace('`', '\\`').replace('$', '\\$').replace('%', '%%') + '"'
profile = os.environ.get('REINSPECT_INSTALL_DEPLOYMENT_PROFILE')
if profile:
    import importlib.util
    spec=importlib.util.spec_from_file_location('deployment',root/'desktop/deployment.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);profile=module.load_profile(profile,root)['path']
command = 'python3 ' + quoted(root / 'desktop/launch.py') + (' --deployment-profile '+quoted(profile) if profile else '')
entry = '\n'.join(['[Desktop Entry]', 'Type=Application', 'Version=1.0', 'Name=ReInspect',
    'Comment=Property operations and inspection workspace',
    'Exec=' + command, 'Icon=reinspect', 'Terminal=false',
    'Categories=Office;Utility;', 'StartupNotify=true', 'StartupWMClass=ReInspect', ''])
path = applications / 'reinspect.desktop'
path.write_text(entry)
path.chmod(0o755)
# Do not assume an English Desktop folder exists, or modify desktop trust settings.
print('Application menu launcher installed: ' + str(path))
print('Double-click this launcher after marking it trusted in your desktop file manager if required.')
print('Keep the extracted source at: ' + str(root))
PY
if command -v update-desktop-database >/dev/null; then
  update-desktop-database "${XDG_DATA_HOME:-$HOME/.local/share}/applications" >/dev/null 2>&1 || true
fi
