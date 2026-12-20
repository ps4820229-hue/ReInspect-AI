#!/usr/bin/env python3
"""Build a relocatable Codex 1 integration handoff without runtime data/secrets."""
import argparse
import hashlib
import json
from pathlib import Path
import stat
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DOCUMENTS = ['LIVE_CAMERA_ARCHITECTURE.md', 'JETSON_CAMERA_STREAM_CONTRACT.md',
             'CAMERA_API_SPECIFICATION.md', 'CAMERA_ACCESS_TEST_RESULTS.md']


def collect():
    paths = [ROOT / name for name in DOCUMENTS]
    paths += [ROOT / name for name in ['backend/app/camera_api.py',
        'backend/app/camera_contracts.py', 'tests/test_camera_access.py',
        'shared/ui/LiveCameraViewer.tsx', 'shared/ui/live-camera.css',
        'shared/ui/cameraState.mjs', 'shared/ui/cameraState.d.mts',
        'tests/camera-state.test.mjs', 'shared/contracts/openapi.json', 'backend/app/camera_v2.py', 'tests/test_camera_v2.py', 'docs/CAMERA_METADATA_V2.md', 'docs/CAMERA_METADATA_V2_TEST_RESULTS.md']]
    paths += list((ROOT / 'shared/contracts').glob('live-camera-*.schema.json'))
    paths += list((ROOT / 'shared/contracts/v2').glob('camera-*.schema.json'))
    paths += list((ROOT / 'verification/camera').glob('*.json'))
    paths += list((ROOT / 'screenshots/camera').glob('*.jpg'))
    paths += [p for p in (ROOT / 'integrations/camera-publisher').rglob('*')
              if p.is_file() and '__pycache__' not in p.parts and p.suffix in ('.py', '.md', '.txt')]
    if not paths or any(not p.is_file() or p.is_symlink() for p in paths):
        raise SystemExit('Camera handoff source is missing or is not a regular file')
    return sorted(set(paths))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=ROOT.parent)
    args = parser.parse_args()
    files = collect()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    output = args.output_dir / 'ReInspect-Camera-Codex1-Handoff.zip'
    manifest = []
    readme = '''# ReInspect on-demand camera integration handoff

Start with docs/CAMERA_METADATA_V2.md for exact decoded-frame correlation,
then JETSON_CAMERA_STREAM_CONTRACT.md and CAMERA_API_SPECIFICATION.md.
integrations/camera-publisher/README.md gives dependency and test commands.
The publisher reference is independently importable/testable. Inject Codex 1's
existing acquisition, inference and reviewed privacy processing; no device is
opened and no model or robot control is included. Optional media dependencies
and an actual two-viewer WebRTC test are included. No credentials are shipped.

backend/ and shared/ui/ are integration review snapshots, not a second server.
Use the full ReInspect-GitHub-Ready.zip to run the complete four-role application.
Camera viewing remains disabled until an administrator binds a scoped publisher,
reviews privacy policy and explicitly grants a permitted viewer access.
Physical Jetson/camera validation remains an integration acceptance step.
'''
    with tempfile.NamedTemporaryFile(dir=args.output_dir, suffix='.zip', delete=False) as temporary:
        temp = Path(temporary.name)
    try:
        with zipfile.ZipFile(temp, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            def put(name, content):
                info = zipfile.ZipInfo('ReInspect-Camera-Codex1-Handoff/' + name, (1980, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = (stat.S_IFREG | 0o644) << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(info, content)
                manifest.append({'path': name, 'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest()})
            put('START_HERE.md', readme.encode())
            for path in files:
                put(path.relative_to(ROOT).as_posix(), path.read_bytes())
            put('MANIFEST.json', (json.dumps({'format_version': 1, 'files': manifest}, indent=2) + '\n').encode())
        with zipfile.ZipFile(temp) as archive:
            if archive.testzip():
                raise RuntimeError('Corrupt camera handoff ZIP')
        temp.replace(output)
        digest = hashlib.sha256(output.read_bytes()).hexdigest()
        output.with_suffix('.zip.sha256').write_text(digest + '  ' + output.name + '\n')
        print(json.dumps({'file': str(output), 'files': len(manifest), 'bytes': output.stat().st_size, 'sha256': digest}))
    finally:
        temp.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
