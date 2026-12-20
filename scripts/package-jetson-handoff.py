#!/usr/bin/env python3
"""Build the public-contract Jetson v2 handoff, without runtime storage or secrets."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import stat
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def collect():
    spec=importlib.util.spec_from_file_location('camera_handoff',ROOT/'scripts/package-camera-handoff.py')
    camera=importlib.util.module_from_spec(spec);spec.loader.exec_module(camera)
    paths=camera.collect()
    names=['CODEX1_CONNECTION_REPLY.md','docs/JETSON_INTEGRATION_V2.md',
           'docs/JETSON_INTEGRATION_V2_TEST_RESULTS.md','docs/PASSIVE_AI_V2.md','docs/SENSOR_INTEGRATION_V2.md',
           'backend/app/hardware_inventory_v2.py','tests/test_hardware_inventory_v2.py','backend/app/integration_access_v2.py','backend/app/integration_sensors_v2.py',
           'backend/app/passive_ai_v2.py','backend/app/integration_models_v2.py',
           'backend/app/device_telemetry.py','backend/app/contracts.py',
           'tests/test_integration_access_v2.py','tests/test_integration_sensors_v2.py',
           'tests/test_passive_ai_v2.py','tests/test_jetson_contract_compatibility.py',
           'tests/test_jetson_migrations_v2.py','tests/test_private_tls_proxy.py',
           'scripts/validate-connection.py','scripts/private-tls-proxy.py',
           'tests/test_receive_jetson_credentials.py','scripts/receive-jetson-credentials.py','scripts/activate-jetson-tunnel.sh','scripts/manage-private-transport.py','deployment/sshd-jetson-tunnel.conf.in',
           'DEPLOYMENT.md','INSTALLATION.md','TESTING.md','shared/CONTRACT_FREEZE.json']
    paths.extend(ROOT/name for name in names)
    paths.extend((ROOT/'backend/alembic/versions').glob('c126d20000*.py'))
    paths.extend((ROOT/'shared/contracts/v2').glob('*.json'))
    paths.extend((ROOT/'shared/contracts/compatibility').glob('*.json'))
    paths.extend(p for p in (ROOT/'docs/jetson-connection').rglob('*') if p.is_file())
    for path in paths:
        if not path.is_file() or path.is_symlink():raise ValueError('Missing/nonregular handoff source: '+str(path.relative_to(ROOT)))
        if path.suffix.lower() in {'.key','.pem','.token','.db','.sqlite','.sqlite3'} or ('credential' in path.name.lower() and path.relative_to(ROOT).as_posix() not in {'scripts/receive-jetson-credentials.py','tests/test_receive_jetson_credentials.py'}):raise ValueError('Private source refused')
        if b'PRIVATE KEY-----' in path.read_bytes():raise ValueError('Private key content refused')
    return sorted(set(paths))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',type=Path,default=ROOT.parent)
    args=parser.parse_args();files=collect();args.output_dir.mkdir(parents=True,exist_ok=True)
    output=args.output_dir/'ReInspect-Codex1-Integration-V2.zip'
    readme='''# ReInspect Jetson integration v2

Read CODEX1_CONNECTION_REPLY.md first for the actual non-secret connection
configuration and outstanding cross-computer/hardware acceptance steps.
docs/JETSON_INTEGRATION_V2.md lists route authority, schema locations and order.
shared/contracts/openapi.json and shared/contracts/v2/ are the receiving contracts.
Use scripts/validate-connection.py only with the documented private TLS origin,
CA and protected local credential input. It does not prove camera/robot readiness.

This handoff contains API review snapshots and the unchanged optional camera
publisher reference. It is not a second standalone application server. Run the
complete independently runnable four-workspace source from ReInspect-GitHub-Ready.zip.
All paths are relocatable. No runtime database, account password, bearer token,
private key, SSH account activation or hardware command is included.

Codex 1 owns the single Jetson USB acquisition/inference pipeline, real outgoing
RTP timestamp instrumentation, sensor acquisition and reviewed privacy filtering.
Do not introduce RealSense. Continuous video is off until explicit authorized
demand, and local AI continues independently when the last viewer stops.
Physical operation remains disabled and commissioning protections stay in force.
'''
    records=[]
    with tempfile.NamedTemporaryFile(dir=args.output_dir,suffix='.zip',delete=False) as temporary:temp=Path(temporary.name)
    try:
        with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
            def put(name,data,mode=0o644):
                info=zipfile.ZipInfo('ReInspect-Codex1-Integration-V2/'+name,(1980,1,1,0,0,0));info.create_system=3
                info.external_attr=(stat.S_IFREG|mode)<<16;info.compress_type=zipfile.ZIP_DEFLATED
                archive.writestr(info,data);records.append({'path':name,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
            put('START_HERE.md',readme.encode())
            for path in files:put(path.relative_to(ROOT).as_posix(),path.read_bytes(),0o755 if path.stat().st_mode&0o111 else 0o644)
            put('MANIFEST.json',(json.dumps({'format_version':2,'physical_operation_enabled':False,'files':list(records)},indent=2)+'\n').encode())
        with zipfile.ZipFile(temp) as archive:
            if archive.testzip():raise ValueError('Corrupt handoff ZIP')
            for row in records[:-1]:
                if hashlib.sha256(archive.read('ReInspect-Codex1-Integration-V2/'+row['path'])).hexdigest()!=row['sha256']:raise ValueError('Manifest mismatch')
        temp.replace(output);digest=hashlib.sha256(output.read_bytes()).hexdigest()
        output.with_suffix('.zip.sha256').write_text(digest+'  '+output.name+'\n')
        print(json.dumps({'name':output.name,'files':len(records),'bytes':output.stat().st_size,'sha256':digest}))
    finally:temp.unlink(missing_ok=True)

if __name__=='__main__':main()
