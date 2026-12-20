#!/usr/bin/env python3
import sys,os,subprocess,json,time,signal,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];RUNTIME=Path(os.environ.get('REINSPECT_RUNTIME',ROOT/'.runtime')).resolve();RUNTIME.mkdir(exist_ok=True)
PID=RUNTIME/'server.pid'
os.chdir(ROOT)
try:
 from dotenv import dotenv_values
 for key,value in dotenv_values(ROOT/'.env').items():
  if value is not None:os.environ.setdefault(key,value)
except ImportError:pass
port=int(os.environ.get('REINSPECT_PORT','8787'));host=os.environ.get('REINSPECT_HOST','127.0.0.1')
if host not in ['127.0.0.1','localhost']:raise SystemExit('This local demo binds to loopback only.')
def own_process():
 try:
  pid=int(PID.read_text());cmd=Path(f'/proc/{pid}/cmdline').read_bytes().decode().replace('\0',' ')
  return pid if 'uvicorn' in cmd and str(ROOT/'backend') in cmd else None
 except (OSError,ValueError):return None
command=sys.argv[1] if len(sys.argv)>1 else 'status'
if command=='start':
 pid=own_process()
 if pid:print(f'ReInspect already running. Manager: http://127.0.0.1:{port}/manager/');raise SystemExit(0)
 frontend=Path(os.environ.get('REINSPECT_FRONTEND_ROOT',ROOT))
 for application in ['admin','manager','resident','worker']:
  if not (frontend/(application+'-app')/'dist/index.html').is_file():raise SystemExit('Run ./scripts/setup.sh first: built frontend is missing.')
 subprocess.run([sys.executable,'-m','alembic','-c','backend/alembic.ini','upgrade','head'],check=True)
 log=open(RUNTIME/'server.log','a')
 p=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--app-dir',str(ROOT/'backend'),'--host',host,'--port',str(port),'--workers','1','--timeout-graceful-shutdown','5'],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True)
 PID.write_text(str(p.pid))
 for _ in range(80):
  if p.poll() is not None:raise SystemExit('Server did not start; see .runtime/server.log')
  try:
   with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/v1/health',timeout=.3) as r:
    data=json.load(r)
    if data.get('physical_dispatch_enabled') is False:break
  except OSError:time.sleep(.15)
 else:raise SystemExit('Readiness timeout; see .runtime/server.log')
 if os.environ.get('REINSPECT_WORKSPACE')=='production':print(f'Administrator: http://127.0.0.1:{port}/admin/\nManager: http://127.0.0.1:{port}/manager/\nResident: http://127.0.0.1:{port}/resident/\nWorker: http://127.0.0.1:{port}/worker/\nExisting manager sign-in retained. Provision administrators explicitly with scripts/provision-admin.py. Residents and workers join by manager invitation.\nStop: ./scripts/stop-manager.sh')
 else:print(f'Administrator: http://127.0.0.1:{port}/admin/\nManager:  http://127.0.0.1:{port}/manager/\nResident: http://127.0.0.1:{port}/resident/\nWorker:   http://127.0.0.1:{port}/worker/\nAPI:      http://127.0.0.1:{port}/api/v1/docs\nCredentials: .runtime/credentials.json\nStop: ./scripts/stop-demo.sh')
elif command=='stop':
 pid=own_process()
 if not pid:print('No project-owned server is running.');PID.unlink(missing_ok=True);raise SystemExit(0)
 try:os.kill(pid,signal.SIGTERM)
 except ProcessLookupError:pass
 # Allow Uvicorn to close active WebSocket connections and finish its lifespan.
 # Keep ownership information if shutdown fails; never report a running process
 # as stopped or terminate an unrelated process.
 deadline=time.monotonic()+12
 while own_process() and time.monotonic()<deadline:time.sleep(.1)
 if own_process():raise SystemExit('ReInspect is still shutting down. PID file retained; retry stop or inspect .runtime/server.log.')
 PID.unlink(missing_ok=True);print('ReInspect server stopped.')
else:print('running' if own_process() else 'stopped')
