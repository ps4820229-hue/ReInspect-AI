#!/usr/bin/env python3
"""Linux desktop lifecycle; only manages its own XDG workspace and child server."""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import http.cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import threading
import time
from urllib.parse import parse_qs, urlsplit
from urllib.parse import quote
from urllib.request import ProxyHandler, Request, build_opener
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
APPS = ('manager', 'admin', 'resident', 'worker')


def private_directory(path):
    path = Path(path)
    if path.is_symlink():
        raise ValueError('Desktop storage must not be a symbolic link.')
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    if path.stat().st_uid != os.getuid():
        raise ValueError('Desktop storage must belong to the current user.')
    path.chmod(0o700)
    return path.resolve()


def storage_paths(name='reinspect-desktop'):
    data = private_directory(Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local/share')) / name)
    state = private_directory(Path(os.environ.get('XDG_STATE_HOME', Path.home() / '.local/state')) / name)
    return data, state


def safe_environment(runtime, port):
    env = os.environ.copy()
    # Never inherit an operator's active database, map store or live connection configuration.
    for key in tuple(env):
        if key.startswith('REINSPECT_') or key in ('DATABASE_URL', 'ROBOT_MODE', 'PHYSICAL_DISPATCH_ENABLED', 'ALLOW_LIVE_CONNECTION'):
            env.pop(key)
    env.update(REINSPECT_WORKSPACE='production', REINSPECT_RUNTIME=str(runtime),
               DATABASE_URL='sqlite:///' + str(runtime / 'reinspect.db'),
               REINSPECT_MAP_STORAGE=str(runtime / 'map-storage'),
               REINSPECT_FRONTEND_ROOT=str(ROOT), REINSPECT_HOST='127.0.0.1',
               REINSPECT_PORT=str(port), REINSPECT_SIMULATOR='false', ROBOT_MODE='replay',
               PHYSICAL_DISPATCH_ENABLED='false', ALLOW_LIVE_CONNECTION='false',
               FORWARDED_ALLOW_IPS='127.0.0.1', PYTHONPATH=str(ROOT / 'backend'))
    return env


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def fetch_json(url, timeout=2):
    with build_opener(ProxyHandler({})).open(url, timeout=timeout) as response:
        return json.load(response)


def stop_child(child):
    if child is None or child.poll() is not None:
        return
    child.terminate()
    try:
        child.wait(timeout=12)
    except subprocess.TimeoutExpired:
        child.kill()
        child.wait(timeout=5)


class Desktop:
    def __init__(self, data, state):
        self.data, self.state = data, state
        self.runtime = private_directory(data / 'workspace')
        self.token = secrets.token_urlsafe(32)
        self.child = None
        self.httpd = None
        self.shutdown = threading.Event()
        self.action_lock = threading.Lock()
        self.status = {'stage': 'starting', 'message': 'Preparing your workspace', 'connected': False, 'origin': None}
        self.python = None
        self.port = None
        self.log = None

    def update(self, **values):
        self.status = {**self.status, **values}

    def run_checked(self, args, *, env=None, input=None, cancellable=False):
        command = subprocess.Popen(args, cwd=ROOT, env=env, text=True,
                                   stdin=subprocess.PIPE if input is not None else subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        deadline = time.monotonic() + 600
        try:
            first = True
            while True:
                try:
                    command.communicate(input=input if first else None, timeout=.5)
                    break
                except subprocess.TimeoutExpired:
                    first = False
                    if time.monotonic() >= deadline or cancellable and self.shutdown.is_set():
                        stop_child(command)
                        raise ValueError('Setup stopped. Existing workspace storage was retained.') from None
        finally:
            if command.stdout:
                command.stdout.close()
            if command.stdin:
                command.stdin.close()
        if command.returncode:
            # Third-party diagnostics can include environment details. Retain no captured output.
            raise ValueError('A setup command failed. Check dependencies and the desktop installation guide; existing storage was retained.')

    def prepare_dependencies(self):
        probe = 'import fastapi,uvicorn,sqlalchemy,alembic,PIL,multipart,httpx,dotenv,qrcode'
        project_python = ROOT / '.venv/bin/python'
        venv = self.data / 'venv'
        candidates = (project_python, venv / 'bin/python')
        expected = hashlib.sha256((ROOT / 'backend/requirements-lock.txt').read_bytes()).hexdigest()
        for candidate in candidates:
            if candidate.is_file() and subprocess.run([str(candidate), '-c', probe], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
                # A project environment is operator-managed. Packaged environments are pinned and updated when requirements change.
                if candidate == project_python or (venv / 'requirements.sha256').is_file() and (venv / 'requirements.sha256').read_text() == expected:
                    self.python = str(candidate)
                    return
        self.update(message='Installing locked Python dependencies. Internet access may be required.')
        if not (venv / 'bin/python').is_file():
            try:
                self.run_checked([sys.executable, '-m', 'venv', str(venv)], cancellable=True)
            except ValueError:
                if self.shutdown.is_set():
                    raise
                # Some distributions split ensurepip from their Python interpreter.
                # Bootstrap pip only into the new private venv, never into system Python.
                self.run_checked([sys.executable, '-m', 'venv', '--without-pip', str(venv)], cancellable=True)
        if subprocess.run([str(venv / 'bin/python'), '-m', 'pip', '--version'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
            site = subprocess.run([str(venv / 'bin/python'), '-c', 'import sysconfig;print(sysconfig.get_paths()["purelib"])'],
                                  check=True, capture_output=True, text=True).stdout.strip()
            self.run_checked([sys.executable, '-m', 'pip', 'install', '--disable-pip-version-check', '--target', site, 'pip==25.1.1'], cancellable=True)
        self.python = str(venv / 'bin/python')
        self.run_checked([self.python, '-m', 'pip', 'install', '--disable-pip-version-check', '-r', str(ROOT / 'backend/requirements-lock.txt')], cancellable=True)
        (venv / 'requirements.sha256').write_text(expected)

    def start(self):
        try:
            with self.action_lock:
                for name in APPS:
                    if not (ROOT / (name + '-app/dist/index.html')).is_file():
                        raise ValueError('A built frontend is missing. Run the documented source setup before launching.')
                self.prepare_dependencies()
                if self.shutdown.is_set():
                    return
                database = self.runtime / 'reinspect.db'
                if not database.exists():
                    self.update(stage='setup', message='Create the first manager account for this separate desktop workspace.')
                    return
                self.start_backend()
        except Exception as error:
            self.update(stage='error', message=str(error) if isinstance(error, ValueError) else 'Startup failed. Check the desktop installation guide and retained workspace.', connected=False)

    def provision(self, body):
        if self.status['stage'] != 'setup' or not self.action_lock.acquire(blocking=False):
            raise ValueError('Workspace setup is not available.')
        try:
            password = body.get('password', '')
            if not isinstance(password, str) or not 12 <= len(password) <= 200 or '\n' in password or '\r' in password:
                raise ValueError('Use a private password of 12–200 characters, without line breaks.')
            self.update(stage='starting', message='Creating your empty property workspace')
            self.run_checked([self.python, str(ROOT / 'scripts/init-workspace.py'), '--username', body.get('username', 'manager'),
                              '--property-name', body.get('property_name', 'Property workspace')],
                             env=safe_environment(self.runtime, 0), input=password + '\n' + password + '\n')
            self.start_backend()
        except Exception:
            if not (self.runtime / 'reinspect.db').exists():
                self.update(stage='setup', message='Setup was not completed. Check the form values and try again.')
            else:
                self.update(stage='error', message='Setup could not finish. Existing storage was retained for review.')
            raise ValueError('Workspace setup failed. No password was logged.') from None
        finally:
            body.pop('password', None)
            self.action_lock.release()

    def start_backend(self):
        database = self.runtime / 'reinspect.db'
        if database.is_symlink():
            raise ValueError('Workspace database must not be a symbolic link.')
        database.chmod(0o600)
        # Consistent SQLite backup precedes all automatic upgrades. Never initialize over existing accounts.
        backups = private_directory(self.data / 'backups')
        backup = backups / ('workspace-' + time.strftime('%Y%m%d-%H%M%S') + '-' + secrets.token_hex(3) + '.sqlite3')
        with sqlite3.connect('file:' + quote(str(database), safe='/') + '?mode=ro', uri=True) as source, sqlite3.connect(backup) as target:
            if source.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                raise ValueError('Database integrity check failed. Restore a verified backup before starting.')
            source.backup(target)
        backup.chmod(0o600)
        self.port = free_port()
        env = safe_environment(self.runtime, self.port)
        self.update(message='Verifying contracts and updating the selected desktop database')
        self.run_checked([self.python, str(ROOT / 'scripts/check-contract-freeze.py')], env=env)
        self.run_checked([self.python, '-m', 'alembic', '-c', 'backend/alembic.ini', 'upgrade', 'head'], env=env)
        self.run_checked([self.python, str(ROOT / 'scripts/local.py'), 'check'], env=env)
        if self.shutdown.is_set():
            return
        self.log = (self.state / 'backend.log').open('a')
        os.chmod(self.state / 'backend.log', 0o600)
        # Child remains owned by this supervisor. No service manager or existing process is touched.
        self.child = subprocess.Popen([self.python, str(ROOT / 'desktop/server-child.py'), str(os.getpid()), self.python, '-m', 'uvicorn', 'app.main:app', '--app-dir', str(ROOT / 'backend'),
                                      '--host', '127.0.0.1', '--port', str(self.port), '--workers', '1', '--timeout-graceful-shutdown', '5'],
                                     cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=self.log, stderr=subprocess.STDOUT)
        origin = 'http://127.0.0.1:' + str(self.port)
        for _ in range(160):
            if self.shutdown.is_set():
                return
            if self.child.poll() is not None:
                raise ValueError('The background server stopped during startup. Review the private desktop backend log.')
            try:
                health = fetch_json(origin + '/api/v1/health', .4)
                if health.get('status') == 'ok' and health.get('physical_dispatch_enabled') is False and health.get('allow_live_connection') is False:
                    self.update(stage='ready', message='Your workspace is ready', connected=True, origin=origin)
                    return
            except Exception:
                pass
            self.shutdown.wait(.15)
        stop_child(self.child)
        raise ValueError('Background server readiness timed out. No existing service was stopped.')

    def monitor(self):
        while not self.shutdown.wait(3):
            if self.status['stage'] == 'ready':
                try:
                    if self.child is None or self.child.poll() is not None:
                        raise ValueError('stopped')
                    health = fetch_json(self.status['origin'] + '/api/v1/health')
                    healthy = health.get('status') == 'ok' and health.get('physical_dispatch_enabled') is False and health.get('allow_live_connection') is False
                except Exception:
                    healthy = False
                self.update(connected=healthy, message='Your workspace is ready' if healthy else 'Connection interrupted. Close ReInspect and reopen it to recover.')

    def close(self):
        self.shutdown.set()
        # Finish an in-progress setup/migration before closing its newly started child.
        with self.action_lock:
            stop_child(self.child)
        if self.log:
            self.log.close()


def handler_for(desktop):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def valid_host(self):
            return self.headers.get('Host') == '127.0.0.1:' + str(self.server.server_port)

        def authorized(self):
            cookie = http.cookies.SimpleCookie()
            try:
                cookie.load(self.headers.get('Cookie', ''))
                return secrets.compare_digest(cookie['reinspect_desktop'].value, desktop.token)
            except (KeyError, http.cookies.CookieError):
                return False

        def send(self, status, body=b'', content='application/json', cookie=False):
            self.send_response(status)
            self.send_header('Content-Type', content)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
            if cookie:
                self.send_header('Set-Cookie', 'reinspect_desktop=' + desktop.token + '; HttpOnly; SameSite=Strict; Path=/')
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_GET(self):
            if not self.valid_host():
                return self.send(403)
            parsed = urlsplit(self.path)
            supplied = parse_qs(parsed.query).get('launch', [''])[0]
            if parsed.path == '/' and supplied and secrets.compare_digest(supplied, desktop.token):
                self.send_response(303)
                self.send_header('Location', '/')
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Referrer-Policy', 'no-referrer')
                self.send_header('Set-Cookie', 'reinspect_desktop=' + desktop.token + '; HttpOnly; SameSite=Strict; Path=/')
                return self.end_headers()
            if not self.authorized():
                return self.send(403, b'{"error":"Open ReInspect from its desktop launcher."}')
            if parsed.path == '/':
                return self.send(200, (ROOT / 'desktop/splash.html').read_bytes(), 'text/html; charset=utf-8')
            if parsed.path == '/icon.svg':
                return self.send(200, (ROOT / 'desktop/assets/reinspect.svg').read_bytes(), 'image/svg+xml')
            if parsed.path == '/status':
                return self.send(200, json.dumps(desktop.status).encode())
            self.send(404)

        def do_POST(self):
            expected = 'http://127.0.0.1:' + str(self.server.server_port)
            if not self.valid_host() or not self.authorized() or self.headers.get('Origin') != expected or self.headers.get('Content-Type') != 'application/json':
                return self.send(403)
            try:
                length = int(self.headers.get('Content-Length', '-1'))
                if not 0 <= length <= 8192:
                    return self.send(413)
                body = json.loads(self.rfile.read(length))
                if not isinstance(body, dict):
                    return self.send(400)
                if self.path == '/quit':
                    desktop.shutdown.set()
                    return self.send(200, b'{"stopping":true}')
                if self.path == '/setup':
                    desktop.provision(body)
                    return self.send(200, b'{"created":true}')
                self.send(404)
            except (ValueError, TypeError):
                self.send(400, b'{"error":"Request could not be completed. Check the desktop status."}')

    return Handler


def open_browser(url):
    # App-mode uses its own profile; no user's browser profile, tabs or login state is changed.
    if os.environ.get('REINSPECT_DESKTOP_BROWSER') != 'browser':
        for executable in ('google-chrome', 'chromium', 'chromium-browser', 'microsoft-edge'):
            browser = shutil.which(executable)
            if browser:
                try:
                    data, _ = storage_paths()
                    profile = private_directory(data / 'browser-profile')
                    process = subprocess.Popen([browser, '--user-data-dir=' + str(profile), '--app=' + url,
                                                '--class=ReInspect', '--no-first-run', '--no-default-browser-check'],
                                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    try:
                        if process.wait(timeout=.5) == 0:
                            return True
                    except subprocess.TimeoutExpired:
                        return True
                    # A browser that cannot start falls through to the system browser.
                    break
                except OSError:
                    break
    try:
        if webbrowser.open(url):
            return True
    except Exception:
        pass
    if shutil.which('xdg-open'):
        try:
            subprocess.Popen(['xdg-open', url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except OSError:
            pass
    print('Open this local desktop session in your browser: ' + url, flush=True)
    return False


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serve', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--no-browser', action='store_true', help='Keep the control center headless; --serve prints its private local URL.')
    parser.add_argument('--stop', action='store_true', help='Cleanly stop this user’s desktop instance only.')
    parser.add_argument('--deployment-profile',type=Path,help='Open an explicitly selected private existing-deployment profile; never provision new accounts.')
    args = parser.parse_args(argv)
    os.umask(0o077)
    profile=None
    if args.deployment_profile:
        import importlib.util
        spec=importlib.util.spec_from_file_location('reinspect_deployment',ROOT/'desktop/deployment.py');deployment=importlib.util.module_from_spec(spec);spec.loader.exec_module(deployment)
        profile=deployment.load_profile(args.deployment_profile,ROOT)
    data, state = storage_paths(deployment.storage_name(profile) if profile else 'reinspect-desktop')
    metadata = state / 'instance.json'
    lock = (state / 'instance.lock').open('a+')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        try:
            info = json.loads(metadata.read_text())
            url = 'http://127.0.0.1:' + str(int(info['port']))
            if args.stop:
                request = Request(url + '/quit', b'{}', {'Cookie': 'reinspect_desktop=' + info['token'], 'Origin': url, 'Content-Type': 'application/json'})
                with build_opener(ProxyHandler({})).open(request, timeout=4):
                    pass
                print('Desktop shutdown requested.')
            elif args.no_browser:
                print(url + '/?launch=' + info['token'])
            else:
                open_browser(url + '/?launch=' + info['token'])
            return 0
        except Exception:
            print('The desktop instance is starting or unavailable. Retry shortly; no process was changed.', file=sys.stderr)
            return 1
    if args.stop:
        print('No desktop instance is running. No process was changed.')
        return 0
    if not args.serve:
        # Detach the supervisor; it acquires the lifetime lock after this parent exits.
        lock.close()
        command = [sys.executable, str(Path(__file__).resolve()), '--serve']
        if args.no_browser:
            command.append('--no-browser')
        if profile:command.extend(['--deployment-profile',profile['path']])
        with (state / 'launcher.log').open('a') as log:
            subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
        print('ReInspect desktop is starting. Private launcher log: ' + str(state / 'launcher.log'))
        return 0
    desktop = deployment.desktop_type(Desktop)(data,state,profile) if profile else Desktop(data, state)
    desktop.httpd = ThreadingHTTPServer(('127.0.0.1', 0), handler_for(desktop))
    desktop.httpd.daemon_threads = True
    metadata.write_text(json.dumps({'port': desktop.httpd.server_port, 'token': desktop.token, 'pid': os.getpid()}))
    metadata.chmod(0o600)
    threading.Thread(target=desktop.httpd.serve_forever, daemon=True).start()
    signal.signal(signal.SIGTERM, lambda *_: desktop.shutdown.set())
    signal.signal(signal.SIGINT, lambda *_: desktop.shutdown.set())
    threading.Thread(target=desktop.start, daemon=True).start()
    threading.Thread(target=desktop.monitor, daemon=True).start()
    url = 'http://127.0.0.1:' + str(desktop.httpd.server_port) + '/?launch=' + desktop.token
    if args.no_browser:
        print(url, flush=True)
    else:
        open_browser(url)
    try:
        desktop.shutdown.wait()
    finally:
        desktop.close()
        desktop.httpd.shutdown()
        desktop.httpd.server_close()
        metadata.unlink(missing_ok=True)
        lock.close()
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as error:
        print('ReInspect desktop: ' + str(error), file=sys.stderr)
        raise SystemExit(1)
