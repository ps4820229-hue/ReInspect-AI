"""Explicit private profile for an existing operator workspace; no provisioning.

The public desktop still defaults to its separate XDG workspace. Profiles are
operator-owned private files and are never part of a release archive.
"""
import hashlib,json,os,signal,socket,sqlite3,ssl,time
from pathlib import Path
from urllib.parse import quote
from urllib.request import ProxyHandler,HTTPSHandler,build_opener


def load_profile(path,root):
    path=Path(path).expanduser()
    if path.is_symlink() or not path.is_file() or path.stat().st_uid!=os.getuid() or path.stat().st_mode&0o077:
        raise ValueError('Deployment profile must be an owner-only regular file belonging to this user.')
    if path.stat().st_size>65536:raise ValueError('Deployment profile is too large.')
    value=json.loads(path.read_text())
    if not isinstance(value,dict) or set(value)-{'version','project_root','runtime','environment','start_existing_tls','start_existing_lan'} or value.get('version')!=1:
        raise ValueError('Unsupported deployment profile.')
    if Path(value.get('project_root','')).resolve()!=root.resolve():raise ValueError('Deployment profile belongs to a different installation.')
    runtime=Path(value.get('runtime',''))
    if not runtime.is_absolute() or runtime.is_symlink() or not runtime.is_dir() or runtime.stat().st_uid!=os.getuid():raise ValueError('Existing deployment storage is invalid.')
    runtime=runtime.resolve();database=runtime/'reinspect.db'
    if database.is_symlink() or not database.is_file():raise ValueError('An existing deployment database is required. No workspace was created.')
    env=value.get('environment')
    allowed=lambda k:k.startswith('REINSPECT_') or k in ('DATABASE_URL','ROBOT_MODE','PHYSICAL_DISPATCH_ENABLED','ALLOW_LIVE_CONNECTION','FORWARDED_ALLOW_IPS')
    if not isinstance(env,dict) or len(env)>100 or any(not isinstance(k,str) or not allowed(k) or not isinstance(v,str) or len(v)>8192 for k,v in env.items()):raise ValueError('Invalid deployment environment.')
    expected={'REINSPECT_HOST':'127.0.0.1','REINSPECT_WORKSPACE':'production','REINSPECT_SIMULATOR':'false','PHYSICAL_DISPATCH_ENABLED':'false','ALLOW_LIVE_CONNECTION':'false','ROBOT_MODE':'replay','REINSPECT_RUNTIME':str(runtime),'DATABASE_URL':'sqlite:///'+str(database)}
    if any(env.get(k)!=v for k,v in expected.items()):raise ValueError('Deployment identity or disabled-motion settings do not match the selected storage.')
    try:port=int(env['REINSPECT_PORT']);assert 1024<=port<=65535
    except (ValueError,KeyError,AssertionError):raise ValueError('Invalid loopback deployment port.') from None
    if 'REINSPECT_FRONTEND_ROOT' in env and Path(env['REINSPECT_FRONTEND_ROOT']).resolve()!=root.resolve():raise ValueError('Deployment frontend must belong to this installation.')
    if type(value.get('start_existing_tls',False)) is not bool:raise ValueError('Invalid TLS startup selection.')
    if value.get('start_existing_tls') and not all((runtime/'jetson-transport'/n).is_file() for n in ('ca.crt','server.crt','server.key')):raise ValueError('Existing TLS files are required; this launcher never creates certificates.')
    if type(value.get('start_existing_lan',False)) is not bool:raise ValueError('Invalid LAN startup selection.')
    if value.get('start_existing_lan') and not all((runtime/'lan-transport'/n).is_file() for n in ('ca.crt','server.crt','server.key','settings.json')):raise ValueError('Existing LAN TLS files are required; this launcher never creates certificates.')
    return {**value,'runtime':str(runtime),'path':str(path.resolve()),'port':port}


def storage_name(profile):
    return 'reinspect-deployment-'+hashlib.sha256(profile['path'].encode()).hexdigest()[:12]


def desktop_type(base):
    class DeploymentDesktop(base):
        def __init__(self,data,state,profile):
            super().__init__(data,state);self.profile=profile;self.runtime=Path(profile['runtime']);self.port=profile['port'];self.origin='http://127.0.0.1:'+str(self.port);self.backend_pid=None;self.tls_pid=None;self.lan_pid=None
            env=os.environ.copy()
            for k in tuple(env):
                if k.startswith('REINSPECT_') or k in ('DATABASE_URL','ROBOT_MODE','PHYSICAL_DISPATCH_ENABLED','ALLOW_LIVE_CONNECTION','FORWARDED_ALLOW_IPS'):env.pop(k)
            env.update(profile['environment']);self.environment=env
        def owned_pid(self,file,kind):
            try:
                pid=int(file.read_text());args=Path(f'/proc/{pid}/cmdline').read_bytes().decode().split('\0')
                root=Path(self.profile['project_root'])
                valid=('uvicorn' in args and str(root/'backend') in args and str(self.port) in args) if kind=='backend' else str(root/'scripts/private-tls-proxy.py') in args and str(self.runtime/'jetson-transport/server.key') in args
                if kind=='lan':valid=args[1:]==[str(root/'scripts/manage-lan-transport.py'),'serve','--directory',str(self.runtime/'lan-transport'),'']
                return pid if valid else None
            except (OSError,ValueError):return None
        def backend_health(self):
            from urllib.request import build_opener,ProxyHandler
            with build_opener(ProxyHandler({})).open(self.origin+'/api/v1/health',timeout=2) as response:h=json.load(response)
            return h.get('status')=='ok' and h.get('physical_dispatch_enabled') is False and h.get('allow_live_connection') is False
        def transport_health(self):
            if not self.profile.get('start_existing_tls'):return None
            try:
                context=ssl.create_default_context(cafile=str(self.runtime/'jetson-transport/ca.crt'))
                with build_opener(ProxyHandler({}),HTTPSHandler(context=context)).open('https://localhost:9443/api/v1/health',timeout=2) as response:h=json.load(response)
                return h.get('status')=='ok' and h.get('physical_dispatch_enabled') is False and h.get('allow_live_connection') is False
            except Exception:return False
        def lan_health(self):
            if not self.profile.get('start_existing_lan'):return None
            try:
                directory=self.runtime/'lan-transport';settings=json.loads((directory/'settings.json').read_text());context=ssl.create_default_context(cafile=str(directory/'ca.crt'))
                with build_opener(ProxyHandler({}),HTTPSHandler(context=context)).open(f"https://{settings['host']}:{settings['port']}/api/v1/health",timeout=2) as response:h=json.load(response)
                return h.get('status')=='ok' and h.get('physical_dispatch_enabled') is False and h.get('allow_live_connection') is False
            except Exception:return False
        def start(self):
            try:
                with self.action_lock:
                    self.prepare_dependencies()
                    if self.shutdown.is_set():return
                    self.run_checked([self.python,'scripts/check-contract-freeze.py'],env=self.environment)
                    pid=self.owned_pid(self.runtime/'server.pid','backend')
                    with socket.socket() as probe:
                        if probe.connect_ex(('127.0.0.1',self.port))==0 and not pid:raise ValueError('Deployment port belongs to an unverified process; no service changed.')
                    if not pid:
                        backups=self.data/'backups';backups.mkdir(mode=0o700,exist_ok=True)
                        path=backups/('before-start-'+str(time.time_ns())+'.sqlite3')
                        with sqlite3.connect('file:'+quote(str(self.runtime/'reinspect.db'),safe='/')+'?mode=ro',uri=True) as source,sqlite3.connect(path) as target:
                            if source.execute('pragma quick_check').fetchone()[0]!='ok':raise ValueError('Existing deployment database failed its integrity check.')
                            source.backup(target)
                        path.chmod(0o600)
                        self.run_checked([self.python,'scripts/manage.py','start'],env=self.environment)
                        self.backend_pid=self.owned_pid(self.runtime/'server.pid','backend')
                        if not self.backend_pid:raise ValueError('Application startup ownership could not be verified.')
                    if not self.backend_health():raise ValueError('Existing application health or safety checks failed.')
                    if self.profile.get('start_existing_tls'):
                        old=self.owned_pid(self.runtime/'jetson-transport/proxy.pid','tls')
                        self.run_checked([self.python,'scripts/manage-private-transport.py','start'],env=self.environment)
                        if not old:self.tls_pid=self.owned_pid(self.runtime/'jetson-transport/proxy.pid','tls')
                    if self.profile.get('start_existing_lan'):
                        old=self.owned_pid(self.runtime/'lan-transport/proxy.pid','lan')
                        self.run_checked([self.python,'scripts/manage-lan-transport.py','start','--directory',str(self.runtime/'lan-transport')],env=self.environment)
                        if not old:self.lan_pid=self.owned_pid(self.runtime/'lan-transport/proxy.pid','lan')
                    self.update(stage='ready',connected=True,origin=self.origin,transport_connected=self.transport_health(),lan_connected=self.lan_health(),deployment_profile=True,owns_backend=bool(self.backend_pid),message='Existing workspace ready. Accounts and integrations retained.')
            except Exception as error:self.update(stage='error',connected=False,message=str(error) if isinstance(error,ValueError) else 'Existing deployment startup failed; storage and credentials were retained.')
        def monitor(self):
            while not self.shutdown.wait(3):
                if self.status['stage']=='ready':
                    try:healthy=bool(self.owned_pid(self.runtime/'server.pid','backend')) and self.backend_health()
                    except Exception:healthy=False
                    self.update(connected=healthy,transport_connected=self.transport_health(),lan_connected=self.lan_health(),message='Existing workspace ready. Accounts and integrations retained.' if healthy else 'Reconnecting to the existing application. Storage and credentials are unchanged.')
        def close(self):
            self.shutdown.set()
            with self.action_lock:
                if self.lan_pid and self.owned_pid(self.runtime/'lan-transport/proxy.pid','lan')==self.lan_pid:self.run_checked([self.python,'scripts/manage-lan-transport.py','stop','--directory',str(self.runtime/'lan-transport')],env=self.environment)
                if self.tls_pid and self.owned_pid(self.runtime/'jetson-transport/proxy.pid','tls')==self.tls_pid:self.run_checked([self.python,'scripts/manage-private-transport.py','stop'],env=self.environment)
                if self.backend_pid and self.owned_pid(self.runtime/'server.pid','backend')==self.backend_pid:self.run_checked([self.python,'scripts/manage.py','stop'],env=self.environment)
            if self.log:self.log.close()
    return DeploymentDesktop
