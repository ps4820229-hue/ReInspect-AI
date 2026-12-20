"""Desktop security/lifecycle tests; no active deployment or hardware connections."""
import http.cookiejar
import importlib.util
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('desktop_launcher', ROOT / 'desktop/launch.py')
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)


class DesktopTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_storage_is_private_and_xdg_relative(self):
        with patch.dict(os.environ, {'XDG_DATA_HOME': str(self.root / 'data'), 'XDG_STATE_HOME': str(self.root / 'state')}):
            data, state = launcher.storage_paths()
        self.assertEqual(data, self.root / 'data/reinspect-desktop')
        self.assertEqual(state.stat().st_mode & 0o777, 0o700)

    def test_symlink_storage_is_refused(self):
        target = self.root / 'actual'
        target.mkdir()
        link = self.root / 'linked'
        link.symlink_to(target, target_is_directory=True)
        with self.assertRaises(ValueError):
            launcher.private_directory(link)

    def test_environment_cannot_reuse_selected_deployment(self):
        with patch.dict(os.environ, {'DATABASE_URL': 'sqlite:////active/production.db', 'REINSPECT_PORT': '8790',
                                    'ALLOW_LIVE_CONNECTION': 'true', 'REINSPECT_CONTROL_ISOLATED': '1',
                                    'REINSPECT_MAP_STORAGE': '/active/maps', 'REINSPECT_RUNTIME': '/active'}):
            env = launcher.safe_environment(self.root, 12345)
        self.assertEqual(env['DATABASE_URL'], 'sqlite:///' + str(self.root / 'reinspect.db'))
        self.assertEqual(env['REINSPECT_HOST'], '127.0.0.1')
        self.assertEqual(env['REINSPECT_PORT'], '12345')
        self.assertEqual(env['ALLOW_LIVE_CONNECTION'], 'false')
        self.assertEqual(env['PHYSICAL_DISPATCH_ENABLED'], 'false')
        self.assertNotIn('REINSPECT_CONTROL_ISOLATED', env)

    def test_stop_child_only_terminates_owned_handle(self):
        own = subprocess.Popen([sys.executable, '-c', 'import time;time.sleep(60)'])
        unrelated = subprocess.Popen([sys.executable, '-c', 'import time;time.sleep(60)'])
        try:
            launcher.stop_child(own)
            self.assertIsNotNone(own.poll())
            self.assertIsNone(unrelated.poll())
        finally:
            unrelated.terminate()
            unrelated.wait()

    def test_quit_cancels_dependency_setup_without_an_orphan(self):
        desktop = launcher.Desktop(launcher.private_directory(self.root / 'data'), launcher.private_directory(self.root / 'state'))
        timer = threading.Timer(.2, desktop.shutdown.set)
        timer.start()
        started = time.monotonic()
        with self.assertRaises(ValueError):
            desktop.run_checked([sys.executable, '-c', 'import time;time.sleep(60)'], cancellable=True)
        self.assertLess(time.monotonic() - started, 4)
        timer.join()

    def test_backend_exits_when_parent_dies(self):
        record = self.root / 'child.pid'
        backend_record = self.root / 'backend.pid'
        backend_code = f'import time,os;open({str(backend_record)!r},"w").write(str(os.getpid()));time.sleep(60)'
        code = ('import subprocess,sys,time,os; '
                f'p=subprocess.Popen([sys.executable,sys.argv[1],str(os.getpid()),sys.executable,"-c",{backend_code!r}]);'
                'open(sys.argv[2],"w").write(str(p.pid));time.sleep(60)')
        parent = subprocess.Popen([sys.executable, '-c', code, str(ROOT / 'desktop/server-child.py'), str(record)])
        child_pid = None
        try:
            for _ in range(100):
                if record.exists() and record.read_text():
                    child_pid = int(record.read_text())
                    break
                time.sleep(.03)
            self.assertIsNotNone(child_pid)
            for _ in range(100):
                if backend_record.exists() and backend_record.read_text():
                    break
                time.sleep(.03)
            self.assertTrue(backend_record.exists())
            backend_pid = int(backend_record.read_text())
            parent.kill()
            parent.wait()
            for _ in range(100):
                proc = Path('/proc') / str(child_pid) / 'stat'
                if not proc.exists() or proc.read_text().split()[2] == 'Z':
                    break
                time.sleep(.03)
            else:
                self.fail('Owned child survived supervisor death')
            proc = Path('/proc') / str(backend_pid) / 'stat'
            self.assertTrue(not proc.exists() or proc.read_text().split()[2] == 'Z', 'Backend survived guardian shutdown')
        finally:
            if parent.poll() is None:
                parent.terminate()
                parent.wait()
            if child_pid:
                try:
                    os.kill(child_pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass

    def test_control_center_requires_capability_host_and_origin(self):
        data = launcher.private_directory(self.root / 'data')
        state = launcher.private_directory(self.root / 'state')
        desktop = launcher.Desktop(data, state)
        server = launcher.ThreadingHTTPServer(('127.0.0.1', 0), launcher.handler_for(desktop))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        origin = 'http://127.0.0.1:' + str(server.server_port)
        opener = build_opener(ProxyHandler({}), HTTPCookieProcessor(http.cookiejar.CookieJar()))
        try:
            with self.assertRaises(HTTPError) as failed:
                opener.open(origin + '/status')
            self.assertEqual(failed.exception.code, 403)
            with opener.open(origin + '/?launch=' + desktop.token) as response:
                self.assertIn(b'ReInspect', response.read())
            with opener.open(origin + '/status') as response:
                self.assertEqual(json.load(response)['stage'], 'starting')
            for headers in ({'Content-Type': 'application/json'}, {'Origin': 'https://untrusted.example', 'Content-Type': 'application/json'},
                            {'Origin': origin, 'Content-Type': 'text/plain'}, {'Origin': origin, 'Content-Type': 'application/json', 'Host': 'untrusted.example'}):
                with self.assertRaises(HTTPError) as failed:
                    opener.open(Request(origin + '/quit', b'{}', headers))
                self.assertEqual(failed.exception.code, 403)
                self.assertFalse(desktop.shutdown.is_set())
            with opener.open(Request(origin + '/quit', b'{}', {'Origin': origin, 'Content-Type': 'application/json'})) as response:
                self.assertTrue(json.load(response)['stopping'])
            self.assertTrue(desktop.shutdown.is_set())
        finally:
            server.shutdown()
            server.server_close()


if __name__ == '__main__':
    unittest.main()
