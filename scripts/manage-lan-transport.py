#!/usr/bin/env python3
"""Separate HTTPS entry point for authenticated clients on one verified private IP.

Never changes the application listener, existing integration TLS material or SSH.
Supply an owner-only runtime directory explicitly. Private keys stay there.
"""
import argparse,importlib.util,ipaddress,json,os,signal,socket,ssl,subprocess,sys,time
from pathlib import Path
from urllib.request import build_opener,ProxyHandler,HTTPSHandler
ROOT=Path(__file__).resolve().parents[1]

def private_ipv4(value):
    value=ipaddress.IPv4Address(value)
    if not any(value in ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
        raise ValueError('Bind one RFC1918 private IPv4 address; wildcard, public and loopback listeners are refused')
    return str(value)

def local_addresses():
    rows=json.loads(subprocess.check_output(['ip','-j','address','show'],text=True))
    return {a['local'] for r in rows if 'UP' in r.get('flags',[]) for a in r.get('addr_info',[]) if a.get('family')=='inet'}

def load(directory):
    if directory.is_symlink() or directory.stat().st_uid!=os.getuid() or directory.stat().st_mode&0o077:
        raise ValueError('LAN transport directory must be owned by this user with permissions 0700')
    path=directory/'settings.json'
    if path.is_symlink() or path.stat().st_uid!=os.getuid() or path.stat().st_mode&0o077:
        raise ValueError('LAN settings must be an owner-only regular file')
    data=json.loads(path.read_text());private_ipv4(data['host'])
    if not all(type(data[k]) is int and 1024<=data[k]<=65535 for k in ['port','backend_port']):raise ValueError('Use unprivileged listener and backend ports')
    return data

def prepare(directory,host,port,backend_port):
    host=private_ipv4(host)
    if host not in local_addresses():raise ValueError('Private bind address is not currently assigned to this laptop')
    for p in [port,backend_port]:
        if not 1024<=p<=65535:raise ValueError('Use unprivileged ports')
    if directory.is_symlink():raise ValueError('Symbolic transport directories are refused')
    directory.mkdir(parents=True,exist_ok=True,mode=0o700)
    if directory.stat().st_uid!=os.getuid() or directory.stat().st_mode&0o077:raise ValueError('Transport directory must be owner-only')
    names=['ca.key','ca.crt','server.key','server.crt','settings.json']
    present=[(directory/n).exists() for n in names]
    expected={'version':1,'host':host,'port':port,'backend_port':backend_port}
    if any(present):
        if not all(present) or load(directory)!=expected:raise ValueError('Existing or partial configuration retained; no certificates or settings overwritten')
        return
    def run(*args):subprocess.run(args,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    old=os.umask(0o077)
    try:
        run('openssl','genpkey','-algorithm','EC','-pkeyopt','ec_paramgen_curve:P-256','-out',str(directory/'ca.key'))
        run('openssl','req','-new','-x509','-key',str(directory/'ca.key'),'-sha256','-days','365','-subj','/CN=ReInspect local client CA','-addext','basicConstraints=critical,CA:TRUE,pathlen:0','-addext','keyUsage=critical,keyCertSign,cRLSign','-out',str(directory/'ca.crt'))
        run('openssl','genpkey','-algorithm','EC','-pkeyopt','ec_paramgen_curve:P-256','-out',str(directory/'server.key'))
        run('openssl','req','-new','-key',str(directory/'server.key'),'-subj','/CN=ReInspect local clients','-out',str(directory/'server.csr'))
        (directory/'server.ext').write_text('subjectAltName=IP:'+host+'\nbasicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\nextendedKeyUsage=serverAuth\n')
        run('openssl','x509','-req','-in',str(directory/'server.csr'),'-CA',str(directory/'ca.crt'),'-CAkey',str(directory/'ca.key'),'-CAcreateserial','-days','90','-sha256','-extfile',str(directory/'server.ext'),'-out',str(directory/'server.crt'))
        (directory/'settings.json').write_text(json.dumps(expected,indent=2)+'\n')
    finally:os.umask(old)

def owned(directory):
    try:
        pid=int((directory/'proxy.pid').read_text());args=Path(f'/proc/{pid}/cmdline').read_bytes().decode().split('\0')
        return pid if args[1:]==[str(ROOT/'scripts/manage-lan-transport.py'),'serve','--directory',str(directory),''] else None
    except (OSError,ValueError,UnicodeError):return None

def check(directory):
    data=load(directory);context=ssl.create_default_context(cafile=str(directory/'ca.crt'))
    opener=build_opener(ProxyHandler({}),HTTPSHandler(context=context))
    with opener.open(f"https://{data['host']}:{data['port']}/api/v1/health",timeout=5) as response:health=json.load(response)
    if health.get('status')!='ok' or health.get('physical_dispatch_enabled') is not False or health.get('allow_live_connection') is not False:raise ValueError('Application health or disabled-motion verification failed')
    return data

def serve(directory):
    import uvicorn
    data=load(directory)
    if data['host'] not in local_addresses():raise ValueError('Configured private IP is no longer assigned; listener not started')
    key=directory/'server.key'
    if key.is_symlink() or not key.is_file() or key.stat().st_uid!=os.getuid() or key.stat().st_mode&0o077:raise ValueError('Private server key must be owner-only')
    spec=importlib.util.spec_from_file_location('reinspect_private_proxy',ROOT/'scripts/private-tls-proxy.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    application=m.Proxy(data['backend_port'],allowed_hosts={f"{data['host']}:{data['port']}"},preserve_client_address=True)
    uvicorn.run(application,host=data['host'],port=data['port'],workers=1,ssl_certfile=str(directory/'server.crt'),ssl_keyfile=str(key),proxy_headers=False,access_log=False,log_level='warning')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('command',choices=['prepare','start','check','stop','serve']);p.add_argument('--directory',type=Path,required=True);p.add_argument('--host');p.add_argument('--port',type=int,default=8443);p.add_argument('--backend-port',type=int,default=8790);a=p.parse_args();directory=a.directory.absolute()
    try:
        if a.command=='prepare':
            if not a.host:raise ValueError('An explicit current private --host is required')
            prepare(directory,a.host,a.port,a.backend_port);print('Separate LAN certificates prepared; no listener started. Share only ca.crt through a trusted channel.');return 0
        if a.command=='serve':serve(directory);return 0
        data=load(directory);pid=owned(directory)
        if a.command=='stop':
            if pid:
                os.kill(pid,signal.SIGTERM)
                for _ in range(60):
                    if not owned(directory):break
                    time.sleep(.1)
                else:raise ValueError('Owned LAN proxy has not stopped; no unrelated process was signaled')
                (directory/'proxy.pid').unlink(missing_ok=True)
            print('Selected LAN proxy stopped; backend and integration services retained.');return 0
        if a.command=='start' and not pid:
            if data['host'] not in local_addresses():raise ValueError('Configured private IP is no longer assigned')
            with socket.socket() as probe:
                if probe.connect_ex((data['host'],data['port']))==0:raise ValueError('LAN port belongs to another listener; no service changed')
            old=os.umask(0o077)
            try:
                with (directory/'proxy.log').open('ab') as log:process=subprocess.Popen([sys.executable,str(ROOT/'scripts/manage-lan-transport.py'),'serve','--directory',str(directory)],cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
                (directory/'proxy.pid').write_text(str(process.pid))
            finally:os.umask(old)
            for _ in range(60):
                try:check(directory);break
                except Exception:
                    if process.poll() is not None:raise ValueError('LAN proxy exited; inspect private proxy.log')
                    time.sleep(.1)
            else:
                if owned(directory)==process.pid:os.kill(process.pid,signal.SIGTERM)
                raise ValueError('LAN verification failed; only this newly started listener was stopped')
        check(directory);print(f"Verified private HTTPS: https://{data['host']}:{data['port']} (system/user trust required on each client). Integration TLS and SSH unchanged.");return 0
    except (ValueError,OSError,subprocess.CalledProcessError) as error:print('LAN transport: '+str(error),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
