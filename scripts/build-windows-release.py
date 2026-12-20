#!/usr/bin/env python3
"""Build the native Windows remote client and a real NSIS installer on Linux."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect_pe(path: Path) -> dict:
    data = path.read_bytes()
    if data[:2] != b'MZ':
        raise ValueError(f'{path.name}: not a Windows executable')
    offset = struct.unpack_from('<I', data, 0x3c)[0]
    if data[offset:offset + 4] != b'PE\0\0':
        raise ValueError(f'{path.name}: invalid PE signature')
    machine, sections = struct.unpack_from('<HH', data, offset + 4)
    optional = offset + 24
    magic = struct.unpack_from('<H', data, optional)[0]
    subsystem = struct.unpack_from('<H', data, optional + 68)[0]
    return {'machine': hex(machine), 'format': {0x10b: 'PE32', 0x20b: 'PE32+'}.get(magic, 'unknown'),
            'subsystem': subsystem, 'sections': sections, 'bytes': len(data), 'sha256': sha256(path)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--toolchain-root', type=Path)
    parser.add_argument('--sevenzip', type=Path, help='Optional 7-Zip binary for independent NSIS payload verification')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    if args.toolchain_root:
        toolchain = args.toolchain_root.resolve()
        env['PATH'] = str(toolchain / 'usr/bin') + os.pathsep + env.get('PATH', '')
        env['NSISDIR'] = str(toolchain / 'usr/share/nsis')
    else:
        toolchain = None
    gcc = shutil.which('x86_64-w64-mingw32-gcc', path=env['PATH']) or shutil.which('x86_64-w64-mingw32-gcc-posix', path=env['PATH'])
    windres = shutil.which('x86_64-w64-mingw32-windres', path=env['PATH'])
    makensis = shutil.which('makensis', path=env['PATH'])
    objdump = shutil.which('x86_64-w64-mingw32-objdump', path=env['PATH'])
    if not all((gcc, windres, makensis, objdump)):
        raise SystemExit('MinGW-w64 GCC/windres/objdump and NSIS are required; no substitute artifact will be generated.')

    from PIL import Image
    with tempfile.TemporaryDirectory(prefix='reinspect-windows-build-') as tmp:
        work = Path(tmp)
        for source in (ROOT / 'desktop/windows').iterdir():
            if source.is_file(): shutil.copy2(source, work / source.name)
        # Reuse the shipped application icon. No generated marketing artwork.
        Image.open(ROOT / 'resident-app/public/icon-512.png').convert('RGBA').save(
            work / 'reinspect.ico', format='ICO', sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
        payload = work / 'payload'
        payload.mkdir()
        (payload / 'WINDOWS_GUIDE.txt').write_text((ROOT / 'desktop/windows/README.md').read_text(), encoding='utf-8')
        resource_command = [windres, '--preprocessor=' + gcc, '--preprocessor-arg=-E', '--preprocessor-arg=-xc', '--preprocessor-arg=-DRC_INVOKED', 'reinspect.rc', '-O', 'coff', '-o', 'reinspect.res']
        if toolchain:
            resource_command += ['-I', str(toolchain / 'usr/x86_64-w64-mingw32/include')]
        subprocess.run(resource_command, cwd=work, env=env, check=True)
        command = [gcc, '-std=c11', '-Wall', '-Wextra', '-Werror', '-Os', '-municode', '-mwindows', '-static', '-s',
                   '-Wl,--dynamicbase,--nxcompat,--high-entropy-va', 'reinspect.c', 'reinspect.res',
                   '-o', str(payload / 'ReInspect.exe'), '-lwinhttp', '-lshell32', '-lcomctl32', '-ladvapi32', '-lgdi32']
        if toolchain:
            command[1:1] = ['-I' + str(toolchain / 'usr/x86_64-w64-mingw32/include')]
        subprocess.run(command, cwd=work, env=env, check=True)
        client = inspect_pe(payload / 'ReInspect.exe')
        if client['machine'] != '0x8664' or client['format'] != 'PE32+' or client['subsystem'] != 2:
            raise SystemExit('Unexpected Windows client architecture or subsystem')
        imports = subprocess.check_output([objdump, '-p', str(payload / 'ReInspect.exe')], text=True, env=env)
        dlls = re.findall(r'DLL Name: (\S+)', imports)
        allowed = {'advapi32.dll','comctl32.dll','gdi32.dll','kernel32.dll','msvcrt.dll','shell32.dll','user32.dll','winhttp.dll'}
        if set(x.lower() for x in dlls) - allowed:
            raise SystemExit('Unexpected non-system client dependency: ' + ', '.join(dlls))
        subprocess.run([makensis, '-V3', f'-DPAYLOAD={payload}', f'-DOUTPUT={output}', 'installer.nsi'], cwd=work, env=env, check=True)
        installer = inspect_pe(output)
        if installer['machine'] != '0x14c' or installer['format'] != 'PE32' or installer['subsystem'] != 2:
            raise SystemExit('Unexpected NSIS installer format')
        sevenzip = args.sevenzip
        if not sevenzip and toolchain and (toolchain / 'usr/lib/p7zip/7z').is_file():
            sevenzip = toolchain / 'usr/lib/p7zip/7z'
        if not sevenzip:
            found = shutil.which('7z', path=env['PATH'])
            if found: sevenzip = Path(found)
        extraction = {'status': 'not run; optional 7-Zip unavailable'}
        if sevenzip:
            subprocess.run([str(sevenzip), 't', str(output)], check=True, capture_output=True)
            extracted = work / 'independent-extraction'
            subprocess.run([str(sevenzip), 'x', '-y', '-o' + str(extracted), str(output)], check=True, capture_output=True)
            if sha256(extracted / 'ReInspect.exe') != client['sha256']:
                raise SystemExit('Installer payload differs from the compiled client')
            expected = {'ReInspect.exe', 'reinspect.ico', 'WINDOWS_GUIDE.txt',
                        '$PLUGINSDIR/System.dll', '$PLUGINSDIR/nsDialogs.dll', '$PLUGINSDIR/modern-wizard.bmp'}
            files = sorted(p.relative_to(extracted).as_posix() for p in extracted.rglob('*') if p.is_file())
            if set(files) != expected:
                raise SystemExit('Unexpected installer payload files: ' + ', '.join(files))
            extraction = {'status': 'PASS', 'installer_integrity': 'PASS',
                          'native_client_hash_match': True, 'files': files}
        report = {'schema_version': '1.0', 'artifact': output.name, 'status': 'built',
                  'implementation': 'native Win32 x86-64 client with Unicode NSIS per-user installer',
                  'client': client, 'client_system_dependencies': dlls, 'installer': installer,
                  'independent_nsis_extraction': extraction,
                  'runtime_testing': {'windows_execution': 'not available on Linux build host',
                                      'installation_test': 'pending real Windows 10/11',
                                      'authenticode_signing': 'not configured; no publisher certificate supplied'},
                  'security': {'tls_validation': 'Windows certificate trust and hostname verification; no bypass',
                               'configuration': 'explicit HTTPS private IPv4/localhost origin; HKCU non-secret settings',
                               'credentials_embedded': False, 'backend_or_hardware_changes': False},
                  'ui': {'dpi_behavior': 'system DPI scaling with bounded work-area sizing; native Windows visual check pending',
                         'workspaces': ['Administrator', 'Manager', 'Resident', 'Worker'],
                         'browser_host': 'existing system browser'},
                  'source_sha256': {p.name: sha256(p) for p in sorted((ROOT/'desktop/windows').iterdir()) if p.is_file()}}
        output.with_suffix('.validation.json').write_text(json.dumps(report, indent=2) + '\n')
        output.with_suffix(output.suffix + '.sha256').write_text(f'{sha256(output)}  {output.name}\n')
        print(json.dumps({'artifact': str(output), 'bytes': output.stat().st_size, 'sha256': sha256(output), 'windows_runtime_tested': False}))


if __name__ == '__main__':
    main()
