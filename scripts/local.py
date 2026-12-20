#!/usr/bin/env python3
"""Validate and manage the existing loopback-only four-workspace service."""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import time
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
APPLICATIONS = ('admin', 'manager', 'resident', 'worker')


def configuration():
    if importlib.util.find_spec('dotenv') is None:
        raise ValueError('Missing runtime dependencies. Run ./scripts/setup.sh first.')
    from dotenv import dotenv_values
    env = {key: value for key, value in dotenv_values(ROOT / '.env', interpolate=False).items() if value is not None}
    env.update(os.environ)
    defaults = {'REINSPECT_WORKSPACE': 'production', 'REINSPECT_HOST': '127.0.0.1',
                'REINSPECT_PORT': '8790', 'ROBOT_MODE': 'replay', 'REINSPECT_SIMULATOR': 'false',
                'PHYSICAL_DISPATCH_ENABLED': 'false', 'ALLOW_LIVE_CONNECTION': 'false',
                'FORWARDED_ALLOW_IPS': '127.0.0.1'}
    for key, value in defaults.items():
        env.setdefault(key, value)
    expected = {key: value for key, value in defaults.items() if key != 'REINSPECT_PORT'}
    for key, value in expected.items():
        if env[key] != value:
            raise ValueError(f'{key} must be {value} for this local production startup. Review .env and shell variables.')
    try:
        port = int(env['REINSPECT_PORT'])
        if not 1024 <= port <= 65535:
            raise ValueError
    except ValueError:
        raise ValueError('REINSPECT_PORT must be an integer from 1024 to 65535.') from None
    runtime = Path(env.get('REINSPECT_RUNTIME', ROOT / '.runtime-production')).expanduser()
    if not runtime.is_absolute():
        runtime = ROOT / runtime
    runtime = runtime.resolve()
    env['REINSPECT_RUNTIME'] = str(runtime)
    env.setdefault('DATABASE_URL', 'sqlite:///' + str(runtime / 'reinspect.db'))
    return env, runtime, port


def database_check(env):
    from sqlalchemy.engine import make_url
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    try:
        url = make_url(env['DATABASE_URL'])
    except Exception:
        raise ValueError('DATABASE_URL is invalid; no database was changed.') from None
    if url.get_backend_name() != 'sqlite' or not url.database or url.database == ':memory:' or url.query:
        raise ValueError('This startup utility supports an existing file-backed SQLite workspace only.')
    database = Path(url.database)
    if not database.is_absolute():
        database = ROOT / database
    database = database.resolve()
    if not database.is_file():
        raise ValueError('Selected database does not exist. Follow INSTALLATION.md provisioning; no database is copied or seeded by this utility.')
    expected = set(ScriptDirectory.from_config(Config(str(ROOT / 'backend/alembic.ini'))).get_heads())
    try:
        with sqlite3.connect('file:' + quote(str(database), safe='/') + '?mode=ro', uri=True, timeout=5) as db:
            if db.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                raise ValueError('Database integrity check failed. Restore a verified backup before starting.')
            if db.execute('PRAGMA foreign_key_check').fetchone():
                raise ValueError('Database contains invalid foreign-key references. Review before starting.')
            revisions = {row[0] for row in db.execute('SELECT version_num FROM alembic_version')}
            marker = db.execute("SELECT value FROM workspace_state WHERE id='environment'").fetchone()
            if not marker or marker[0] != 'production':
                raise ValueError('Selected database is not a provisioned production workspace.')
    except sqlite3.Error:
        raise ValueError('Database connectivity/schema validation failed. Follow the documented backup and migration procedure.') from None
    if revisions != expected:
        raise ValueError('Database migration is required. Back up storage, then run the migration command in DEPLOYMENT.md.')
    # Normalize the selected file so manage.py and its child use this exact DB.
    env['DATABASE_URL'] = 'sqlite:///' + str(database)
    return ', '.join(sorted(revisions))


def dependency_check(env):
    if sys.version_info < (3, 10):
        raise ValueError('Python 3.10 or newer is required.')
    for module in ('fastapi', 'uvicorn', 'sqlalchemy', 'alembic', 'PIL', 'multipart', 'httpx'):
        if importlib.util.find_spec(module) is None:
            raise ValueError(f'Missing Python dependency {module}. Run ./scripts/setup.sh first.')
    frontend = Path(env.get('REINSPECT_FRONTEND_ROOT', ROOT))
    if not frontend.is_absolute():
        frontend = ROOT / frontend
    for application in APPLICATIONS:
        index = frontend / (application + '-app') / 'dist/index.html'
        if not index.is_file():
            raise ValueError(f'{application} frontend is not built. Run npm ci && npm run build.')
    env['REINSPECT_FRONTEND_ROOT'] = str(frontend.resolve())
    frozen = subprocess.run([sys.executable, str(ROOT / 'scripts/check-contract-freeze.py')],
                            cwd=ROOT, env=env, capture_output=True, text=True)
    if frozen.returncode:
        raise ValueError('Frozen integration/authentication contract validation failed. Review scripts/check-contract-freeze.py output; no server was started.')


def owned_process(runtime, port):
    """Match the existing manager's PID, project, bind address and port."""
    try:
        pid = int((runtime / 'server.pid').read_text())
        args = Path(f'/proc/{pid}/cmdline').read_bytes().decode().split('\0')
    except (OSError, ValueError, UnicodeError):
        return None
    if 'uvicorn' not in args or str(ROOT / 'backend') not in args:
        return None
    try:
        bound_host, bound_port = args[args.index('--host') + 1], args[args.index('--port') + 1]
    except (ValueError, IndexError):
        raise ValueError('Project-owned process has unexpected binding arguments. No process was changed.') from None
    if bound_host != '127.0.0.1' or bound_port != str(port):
        raise ValueError('Selected runtime is already running on a different binding/port. Use its original configuration to stop it.')
    return pid


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def health_check(port):
    # Loopback checks never go through a shell-configured remote HTTP proxy.
    opener = build_opener(ProxyHandler({}), NoRedirect)
    origin = f'http://127.0.0.1:{port}'
    with opener.open(Request(origin + '/api/v1/health'), timeout=3) as response:
        health = json.loads(response.read(65536))
    if health.get('status') != 'ok' or health.get('physical_dispatch_enabled') is not False or health.get('allow_live_connection') is not False:
        raise ValueError('Backend health/safety flags did not match the expected configuration.')
    for application in APPLICATIONS:
        with opener.open(Request(origin + '/' + application + '/'), timeout=3) as response:
            page = response.read(1024 * 1024)
            if response.status != 200 or b'<html' not in page.lower() or b'<script' not in page.lower():
                raise ValueError(application + ' workspace did not return the built application.')
    return origin


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('start', 'check', 'stop'), nargs='?', default='start')
    args = parser.parse_args(argv)
    try:
        os.chdir(ROOT)
        env, runtime, port = configuration()
        running = owned_process(runtime, port)
        if args.command == 'stop':
            if not running:
                print('No server owned by this project/runtime is running. No process was changed.')
                return 0
            return subprocess.run([sys.executable, str(ROOT / 'scripts/manage.py'), 'stop'], cwd=ROOT, env=env).returncode
        dependency_check(env)
        revision = database_check(env)
        print('Dependencies, configuration and database verified; schema ' + revision + '.', flush=True)
        if args.command == 'check' and not running:
            print('Service is stopped. Validation completed without starting it.')
            return 0
        started = False
        if not running:
            with socket.socket() as probe:
                if probe.connect_ex(('127.0.0.1', port)) == 0:
                    raise ValueError('Selected port is occupied by a different service. Choose an unused REINSPECT_PORT; no service was stopped.')
            result = subprocess.run([sys.executable, str(ROOT / 'scripts/manage.py'), 'start'], cwd=ROOT, env=env, capture_output=True, text=True)
            if result.returncode:
                raise ValueError('Server startup failed. Inspect the selected runtime server.log. ' + result.stderr.strip()[-500:])
            started = True
        try:
            origin = health_check(port)
        except Exception:
            # An existing instance belongs to the operator; only undo this call's startup.
            if started and owned_process(runtime, port):
                subprocess.run([sys.executable, str(ROOT / 'scripts/manage.py'), 'stop'], cwd=ROOT, env=env, capture_output=True)
            raise ValueError('Health verification failed. Check the selected runtime server.log; a server started by this call was stopped.') from None
        print('All four workspaces are healthy. Physical operation and camera transmission are not started by this utility.')
        for application in APPLICATIONS:
            print(application.capitalize() + ': ' + origin + '/' + application + '/')
        print('Shutdown: ./scripts/stop-local.sh (use the same runtime/port environment).')
        return 0
    except (ValueError, OSError) as error:
        print('ReInspect: ' + str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
