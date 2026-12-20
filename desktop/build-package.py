#!/usr/bin/env python3
"""Build a Debian desktop package from an already sanitised, complete release tree."""
from __future__ import annotations
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def verify_tree(source):
    required = ['PUBLIC_RELEASE.json', 'backend/requirements-lock.txt', 'desktop/launch.py',
                'desktop/server-child.py', 'desktop/deployment.py', 'desktop/splash.html', 'desktop/assets/reinspect.svg',
                'scripts/init-workspace.py', 'scripts/local.py', 'shared/CONTRACT_FREEZE.json']
    required += [app + '-app/dist/index.html' for app in ('admin', 'manager', 'resident', 'worker')]
    for name in required:
        if not (source / name).is_file():
            raise ValueError('Required public release file missing: ' + name)
    for path in source.rglob('*'):
        relative = path.relative_to(source)
        if path.is_symlink():
            raise ValueError('Symbolic links are not permitted in the supplied release tree.')
        if any(part in {'.git', '.venv', 'node_modules', '__pycache__', '.pytest_cache'} or part.startswith('.runtime') for part in relative.parts):
            raise ValueError('Private/development directory in release tree: ' + relative.as_posix())
        if path.is_file() and (path.name == '.env' or path.suffix.lower() in {'.db', '.sqlite', '.sqlite3', '.key', '.pem', '.age', '.token'}):
            raise ValueError('Private/runtime file in release tree: ' + relative.as_posix())


def build(source, output):
    source, output = Path(source).resolve(), Path(output).resolve()
    verify_tree(source)
    if not shutil.which('dpkg-deb'):
        raise ValueError('dpkg-deb is required to build the Linux installation package.')
    output.mkdir(parents=True, exist_ok=True)
    filename = output / 'reinspect-desktop_2.0.0_all.deb'
    with tempfile.TemporaryDirectory(prefix='reinspect-debian-') as temporary:
        package = Path(temporary) / 'package'
        application = package / 'usr/lib/reinspect'
        shutil.copytree(source, application)
        control = package / 'DEBIAN'
        control.mkdir(parents=True)
        size = sum(p.stat().st_size for p in application.rglob('*') if p.is_file()) // 1024 + 1
        (control / 'control').write_text('\n'.join([
            'Package: reinspect-desktop', 'Version: 2.0.0', 'Section: office', 'Priority: optional',
            'Architecture: all', 'Maintainer: ReInspect Project <maintainers@example.invalid>',
            'Depends: python3 (>= 3.10), python3-venv, python3-pip, xdg-utils',
            'Recommends: firefox | chromium | google-chrome-stable', 'Installed-Size: ' + str(size),
            'Description: ReInspect property operations desktop launcher',
            ' Four authenticated workspaces with private user storage and a supervised',
            ' loopback backend. First launch installs pinned Python dependencies.', '']))
        binaries = package / 'usr/bin'
        binaries.mkdir(parents=True)
        wrapper = binaries / 'reinspect'
        wrapper.write_text('#!/bin/sh\nexec python3 /usr/lib/reinspect/desktop/launch.py "$@"\n')
        wrapper.chmod(0o755)
        entries = package / 'usr/share/applications'
        entries.mkdir(parents=True)
        (entries / 'reinspect.desktop').write_text('\n'.join([
            '[Desktop Entry]', 'Type=Application', 'Version=1.0', 'Name=ReInspect',
            'Comment=Property operations and inspection workspace', 'Exec=reinspect',
            'Icon=reinspect', 'Terminal=false', 'Categories=Office;Utility;',
            'StartupNotify=true', 'StartupWMClass=ReInspect', '']))
        icons = package / 'usr/share/icons/hicolor/scalable/apps'
        icons.mkdir(parents=True)
        shutil.copyfile(source / 'desktop/assets/reinspect.svg', icons / 'reinspect.svg')
        for path in package.rglob('*'):
            if path.is_dir():
                path.chmod(0o755)
            elif path != wrapper:
                path.chmod(0o755 if path.stat().st_mode & 0o111 else 0o644)
        subprocess.run(['dpkg-deb', '--root-owner-group', '--build', str(package), str(filename)], check=True, stdout=subprocess.PIPE)
    digest = hashlib.sha256(filename.read_bytes()).hexdigest()
    filename.with_suffix('.deb.sha256').write_text(digest + '  ' + filename.name + '\n')
    return filename, digest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-tree', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    options = parser.parse_args()
    result, digest = build(options.source_tree, options.output)
    print(str(result))
    print('SHA256: ' + digest)
