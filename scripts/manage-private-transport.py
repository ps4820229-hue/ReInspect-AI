#!/usr/bin/env python3
"""Prepare/start/check/stop the optional loopback-only Jetson TLS endpoint."""
import argparse,importlib.util,json,os,signal,socket,ssl,subprocess,sys,time
from pathlib import Path
from urllib.request import build_opener,ProxyHandler,HTTPSHandler,Request
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('reinspect_local_transport',ROOT/'scripts/local.py')
local=importlib.util.module_from_spec(spec);spec.loader.exec_module(local)


def prepare(directory):
 directory.mkdir(parents=True,exist_ok=True,mode=0o700);directory.chmod(0o700)
 names=['ca.key','ca.crt','server.key','server.crt']
 present=[(directory/n).exists() for n in names]
 if any(present):
  if not all(present):raise ValueError('Partial TLS configuration retained for operator review; no keys overwritten')
  return
 def run(*args):subprocess.run(args,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 run('openssl','genpkey','-algorithm','EC','-pkeyopt','ec_paramgen_curve:P-256','-out',str(directory/'ca.key'))
 (directory/'ca.key').chmod(0o600)
 run('openssl','req','-new','-x509','-key',str(directory/'ca.key'),'-sha256','-days','365','-subj','/CN=ReInspect private integration CA','-addext','basicConstraints=critical,CA:TRUE,pathlen:0','-addext','keyUsage=critical,keyCertSign,cRLSign','-out',str(directory/'ca.crt'))
 run('openssl','genpkey','-algorithm','EC','-pkeyopt','ec_paramgen_curve:P-256','-out',str(directory/'server.key'))
 (directory/'server.key').chmod(0o600)
 run('openssl','req','-new','-key',str(directory/'server.key'),'-subj','/CN=localhost','-out',str(directory/'server.csr'))
 (directory/'server.ext').write_text('subjectAltName=DNS:localhost,IP:127.0.0.1\nbasicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\nextendedKeyUsage=serverAuth\n')
 run('openssl','x509','-req','-in',str(directory/'server.csr'),'-CA',str(directory/'ca.crt'),'-CAkey',str(directory/'ca.key'),'-CAcreateserial','-days','364','-sha256','-extfile',str(directory/'server.ext'),'-out',str(directory/'server.crt'))


def owned(directory):
 try:
  pid=int((directory/'proxy.pid').read_text());args=[arg for arg in Path(f'/proc/{pid}/cmdline').read_bytes().decode().split('\0') if arg]
  # Match the exact command this utility creates; a wrapper merely mentioning
  # project paths must never authorize killing an unrelated process.
  expected=[str(ROOT/'scripts/private-tls-proxy.py'),'--cert',str(directory/'server.crt'),'--key',str(directory/'server.key'),'--backend-port']
  if len(args)!=8 or args[1:7]!=expected or not 1024<=int(args[7])<=65535:return None
  return pid
 except (OSError,ValueError,UnicodeError):return None


def verify(directory):
 context=ssl.create_default_context(cafile=str(directory/'ca.crt'))
 client=build_opener(ProxyHandler({}),HTTPSHandler(context=context),local.NoRedirect)
 with client.open(Request('https://localhost:9443/api/v1/health'),timeout=4) as response:
  result=json.loads(response.read(65536))
 if result.get('status')!='ok' or result.get('physical_dispatch_enabled') is not False or result.get('allow_live_connection') is not False:raise ValueError('Upstream health/safety checks failed')
 return result


def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=['prepare','start','check','stop']);args=parser.parse_args()
 try:
  env,runtime,port=local.configuration();directory=runtime/'jetson-transport';pid=owned(directory)
  if args.command=='prepare':
   prepare(directory);print('Loopback TLS certificates prepared. Share only ca.crt; keep both .key files private. No listener started.');return 0
  if args.command=='stop':
   if pid:
    os.kill(pid,signal.SIGTERM)
    for _ in range(50):
     if not owned(directory):break
     time.sleep(.1)
    if owned(directory):raise ValueError('Proxy did not stop; inspect the selected runtime without killing unrelated services')
    (directory/'proxy.pid').unlink(missing_ok=True)
   print('Selected private TLS proxy stopped or already absent. Application backend retained.');return 0
  if args.command=='check':verify(directory);print('Verified local TLS/hostname, backend and disabled-motion flags. Remote SSH/media route is not implied.');return 0
  for name in ['ca.crt','server.crt','server.key']:
   if not (directory/name).is_file():raise ValueError('Prepare TLS material explicitly first: scripts/manage-private-transport.py prepare')
  if not pid:
   with socket.socket() as probe:
    if probe.connect_ex(('127.0.0.1',9443))==0:raise ValueError('9443 belongs to another process; no process was changed')
   os.umask(0o077)
   with (directory/'proxy.log').open('ab') as log:
    process=subprocess.Popen([sys.executable,str(ROOT/'scripts/private-tls-proxy.py'),'--cert',str(directory/'server.crt'),'--key',str(directory/'server.key'),'--backend-port',str(port)],cwd=ROOT,env=env,stdout=log,stderr=log,start_new_session=True)
   (directory/'proxy.pid').write_text(str(process.pid));pid=process.pid
   for _ in range(40):
    try:verify(directory);break
    except Exception:
     if process.poll() is not None:raise ValueError('TLS proxy exited; inspect its private proxy.log')
     time.sleep(.1)
   else:
    if owned(directory)==pid:os.kill(pid,signal.SIGTERM)
    raise ValueError('TLS health failed; proxy started by this call was stopped')
  verify(directory)
  print('Private TLS: https://localhost:9443 (127.0.0.1 only). Application remains on its existing loopback port.')
  print('Public trust file: '+str(directory/'ca.crt'))
  print('Shutdown: .venv/bin/python scripts/manage-private-transport.py stop')
  return 0
 except (ValueError,OSError,subprocess.CalledProcessError) as error:
  print('Private transport: '+str(error),file=sys.stderr);return 1

if __name__=='__main__':raise SystemExit(main())
