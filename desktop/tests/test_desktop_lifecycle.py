"""Full launcher lifecycle against disposable XDG storage and an unused loopback port."""
import http.cookiejar
import json
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from urllib.error import URLError
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless((ROOT / '.venv/bin/python').exists() or os.environ.get('REINSPECT_DESKTOP_TEST_BOOTSTRAP') == '1', 'A source Python environment is required; set REINSPECT_DESKTOP_TEST_BOOTSTRAP=1 to test fresh private dependency installation')
class LifecycleTests(unittest.TestCase):
    def test_new_workspace_single_instance_accounts_preserved_and_shutdown(self):
        with tempfile.TemporaryDirectory(prefix='reinspect-desktop-test-') as temporary:
            path = Path(temporary)
            env = {**os.environ, 'XDG_DATA_HOME': str(path / 'data'), 'XDG_STATE_HOME': str(path / 'state')}
            metadata = path / 'state/reinspect-desktop/instance.json'
            database = path / 'data/reinspect-desktop/workspace/reinspect.db'
            process = subprocess.Popen([sys.executable, str(ROOT / 'desktop/launch.py'), '--serve', '--no-browser'],
                                       cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            opener = build_opener(ProxyHandler({}), HTTPCookieProcessor(http.cookiejar.CookieJar()))
            try:
                for _ in range(200):
                    if process.poll() is not None:
                        self.fail('Desktop stopped before control center became available')
                    if metadata.exists():
                        try:
                            info = json.loads(metadata.read_text())
                            break
                        except ValueError:
                            pass
                    time.sleep(.05)
                else:
                    self.fail('Control center timed out')
                origin = 'http://127.0.0.1:' + str(info['port'])
                with opener.open(origin + '/?launch=' + info['token']):
                    pass
                for _ in range(1800):
                    with opener.open(origin + '/status') as response:
                        status = json.load(response)
                    if status['stage'] in ('setup', 'error'):
                        break
                    time.sleep(.1)
                self.assertEqual(status['stage'], 'setup', status['message'])
                password = secrets.token_urlsafe(24)
                body = json.dumps({'username': 'manager', 'property_name': 'Isolated lifecycle property', 'password': password}).encode()
                with opener.open(Request(origin + '/setup', body, {'Origin': origin, 'Content-Type': 'application/json'}), timeout=90):
                    pass
                with opener.open(origin + '/status') as response:
                    status = json.load(response)
                self.assertEqual(status['stage'], 'ready', status['message'])
                self.assertTrue(status['connected'])
                # Allow first-run request/startup threads to finish and multiple monitor cycles.
                time.sleep(3.5)
                with opener.open(origin + '/status') as response:
                    self.assertTrue(json.load(response)['connected'])
                backend = status['origin']
                self.assertNotEqual(backend, 'http://127.0.0.1:8790')
                for app in ('admin', 'manager', 'resident', 'worker'):
                    with opener.open(backend + '/' + app + '/') as response:
                        self.assertEqual(response.status, 200)
                with sqlite3.connect(database) as db:
                    accounts_before = db.execute('SELECT id,username,password_hash FROM users ORDER BY id').fetchall()
                    properties_before = db.execute('SELECT id,name FROM properties ORDER BY id').fetchall()
                duplicate = subprocess.run([sys.executable, str(ROOT / 'desktop/launch.py'), '--no-browser'], env=env,
                                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=15)
                self.assertEqual(duplicate.returncode, 0)
                self.assertEqual(json.loads(metadata.read_text())['pid'], process.pid)
                self.assertIn(origin, duplicate.stdout)
                stop = subprocess.run([sys.executable, str(ROOT / 'desktop/launch.py'), '--stop'], env=env,
                                      capture_output=True, text=True, timeout=15)
                self.assertEqual(stop.returncode, 0)
                process.wait(timeout=25)
                self.assertEqual(process.returncode, 0)
                self.assertFalse(metadata.exists())
                with self.assertRaises((URLError, OSError)):
                    opener.open(backend + '/api/v1/health', timeout=1)
                process.stderr.close()
                # Reopen an existing desktop database, migrate idempotently and retain original accounts.
                process = subprocess.Popen([sys.executable, str(ROOT / 'desktop/launch.py'), '--serve', '--no-browser'],
                                           cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
                for _ in range(200):
                    if metadata.exists():
                        try:
                            info = json.loads(metadata.read_text())
                            break
                        except ValueError:
                            pass
                    time.sleep(.05)
                origin = 'http://127.0.0.1:' + str(info['port'])
                with opener.open(origin + '/?launch=' + info['token']):
                    pass
                for _ in range(600):
                    with opener.open(origin + '/status') as response:
                        status = json.load(response)
                    if status['stage'] in ('ready', 'error'):
                        break
                    time.sleep(.1)
                self.assertEqual(status['stage'], 'ready', status['message'])
                with sqlite3.connect(database) as db:
                    self.assertEqual(db.execute('SELECT id,username,password_hash FROM users ORDER BY id').fetchall(), accounts_before)
                    self.assertEqual(db.execute('SELECT id,name FROM properties ORDER BY id').fetchall(), properties_before)
                self.assertGreaterEqual(len(list((path / 'data/reinspect-desktop/backups').glob('*.sqlite3'))), 2)
                process.terminate()
                process.wait(timeout=25)
                self.assertEqual(process.returncode, 0)
                self.assertFalse(metadata.exists())
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=25)
                if process.stderr:
                    process.stderr.close()


if __name__ == '__main__':
    unittest.main()
