#!/usr/bin/env python3
"""Install and smoke-test a release ZIP in disposable, isolated local storage.

Explicitly executes the reviewed source archive and installs its pinned dependencies.
Does not read an existing workspace, stop an existing server, or contact hardware.
The optional --output report contains public test outcomes, never credentials.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import secrets
import shutil
import socket
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time
from urllib.request import ProxyHandler, build_opener
import zipfile


def extract(archive: Path, destination: Path) -> Path:
    with zipfile.ZipFile(archive) as package:
        entries = package.infolist()
        if len(entries) > 20000 or sum(entry.file_size for entry in entries) > 1024 ** 3:
            raise ValueError('Archive exceeds the source review size limit.')
        names = [entry.filename for entry in entries]
        if len(names) != len(set(names)):
            raise ValueError('Archive contains duplicate names.')
        for entry in entries:
            parts = PurePosixPath(entry.filename).parts
            if (entry.filename.startswith('/') or '\\' in entry.filename or '..' in parts
                    or stat.S_ISLNK(entry.external_attr >> 16)):
                raise ValueError('Archive contains an unsafe path or symbolic link.')
        package.extractall(destination)
        for entry in entries:
            if not entry.is_dir() and (entry.external_attr >> 16) & 0o111:
                (destination / entry.filename).chmod(0o755)
    candidates = [directory.parent for directory in destination.rglob('package.json')
                  if (directory.parent / 'scripts/setup.sh').is_file()]
    if len(candidates) != 1:
        raise ValueError('Expected exactly one ReInspect source root.')
    return candidates[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--port', type=int, default=8821)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--keep', action='store_true', help='Keep disposable source/logs for local investigation.')
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error('Choose an unprivileged TCP port.')
    with socket.socket() as probe:
        if probe.connect_ex(('127.0.0.1', args.port)) == 0:
            parser.error('Port is occupied. No existing service was changed.')
    stage = Path(tempfile.mkdtemp(prefix='reinspect-release-'))
    stage.chmod(0o700)
    result = {'archive': args.archive.name,
              'archive_sha256': hashlib.file_digest(args.archive.open('rb'), 'sha256').hexdigest()
              if hasattr(hashlib, 'file_digest') else hashlib.sha256(args.archive.read_bytes()).hexdigest(),
              'isolated_storage': True, 'existing_workspaces_read': False,
              'hardware_or_ssh_operations': False, 'passed': False}
    root = None
    env = None
    started = False
    log = stage / 'install-and-start.log'
    try:
        root = extract(args.archive.resolve(), stage / 'source')
        env = {key: value for key, value in os.environ.items()
               if not key.startswith(('REINSPECT_', 'DATABASE_', 'PHYSICAL_', 'ALLOW_LIVE_'))}
        runtime = stage / 'isolated-storage'
        runtime.mkdir(mode=0o700)
        env.update(REINSPECT_WORKSPACE='production', REINSPECT_RUNTIME=str(runtime),
                   DATABASE_URL='sqlite:///' + str(runtime / 'reinspect.db'),
                   REINSPECT_HOST='127.0.0.1', REINSPECT_PORT=str(args.port),
                   REINSPECT_SIMULATOR='false', ROBOT_MODE='replay',
                   PHYSICAL_DISPATCH_ENABLED='false', ALLOW_LIVE_CONNECTION='false')

        def run(command, *, input_text=None, timeout=900):
            with log.open('a') as output:
                completed = subprocess.run(command, cwd=root, env=env, input=input_text,
                                           text=True, stdout=output, stderr=subprocess.STDOUT,
                                           timeout=timeout)
            if completed.returncode:
                raise RuntimeError('A clean-install verification step failed; review the retained private log.')

        before = time.monotonic()
        run(['bash', 'scripts/setup.sh'])
        result['dependencies_installed_in_extraction'] = True
        result['four_frontends_rebuilt'] = True
        result['setup_seconds'] = round(time.monotonic() - before, 2)
        python = str(root / '.venv/bin/python')
        # Invoke the real first-run initializer, supplying its getpass prompts
        # through an isolated child process. No reusable password is shipped or logged.
        initializer = ("import getpass,runpy,sys; secret=sys.stdin.readline().rstrip('\\n'); "
                       "getpass.getpass=lambda prompt:secret; sys.argv=['scripts/init-workspace.py']; "
                       "runpy.run_path('scripts/init-workspace.py',run_name='__main__')")
        run([python, '-c', initializer], input_text=secrets.token_urlsafe(32) + '\n')
        run([python, 'scripts/local.py', 'start'])
        started = True
        opener = build_opener(ProxyHandler({}))
        origin = 'http://127.0.0.1:' + str(args.port)
        with opener.open(origin + '/api/v1/health', timeout=5) as response:
            health = json.load(response)
        assert health['physical_dispatch_enabled'] is False
        assert health['allow_live_connection'] is False
        result['health_safety_flags'] = {'physical_dispatch_enabled': False, 'allow_live_connection': False}
        result['frontend_status'] = {}
        for role in ('admin', 'manager', 'resident', 'worker'):
            with opener.open(origin + '/' + role + '/', timeout=5) as response:
                body = response.read(1024 * 1024)
                assert b'<html' in body.lower() and b'<script' in body.lower()
                result['frontend_status'][role] = response.status
        with sqlite3.connect(runtime / 'reinspect.db') as db:
            result['migration_head'] = db.execute('SELECT version_num FROM alembic_version').fetchone()[0]
            assert db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
            assert not db.execute('PRAGMA foreign_key_check').fetchall()
            before_records = {table: db.execute('SELECT * FROM ' + table + ' ORDER BY id').fetchall()
                              for table in ('users', 'memberships', 'properties')}
        run([python, 'scripts/local.py', 'stop'])
        started = False
        run([python, 'scripts/local.py', 'start'])
        started = True
        with sqlite3.connect(runtime / 'reinspect.db') as db:
            assert all(db.execute('SELECT * FROM ' + table + ' ORDER BY id').fetchall() == rows
                       for table, rows in before_records.items())
        result.update(first_run_initialization=True, clean_restart_preserved_accounts_and_property=True,
                      database_integrity='ok', passed=True)
    except Exception as error:
        result['error_type'] = type(error).__name__
        result['error'] = 'Clean installation did not pass. Private local log retained for investigation.'
    finally:
        if root and env and started:
            try:
                with log.open('a') as output:
                    stopped = subprocess.run([str(root / '.venv/bin/python'), 'scripts/local.py', 'stop'],
                                             cwd=root, env=env, text=True, stdout=output,
                                             stderr=subprocess.STDOUT, timeout=30)
                result['isolated_server_stopped'] = stopped.returncode == 0
                result['passed'] = result['passed'] and result['isolated_server_stopped']
            except Exception:
                result.update(isolated_server_stopped=False, passed=False)
        if result['passed'] and not args.keep:
            shutil.rmtree(stage)
            result['temporary_extraction_removed'] = True
        else:
            # Private path is printed locally, excluded from the portable report.
            print('Local verification directory retained: ' + str(stage), file=sys.stderr)
        public = json.dumps(result, indent=2) + '\n'
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(public)
        print(public, end='')
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
