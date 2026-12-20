#!/usr/bin/env python3
"""Create four curated local submission archives; never publish or include runtime storage."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import stat
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def module(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / file)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def select():
    legacy = module('release_selection', 'package-release.py')
    legacy.SOURCE_DIRECTORIES.add('deployment')
    files, _, links = legacy.collect_files()
    # Current submission evidence only; older files remain in the working project
    # and Git history. Historical source documentation stays for compatibility.
    files = [p for p in files if p.suffix.lower() != '.token' and p.parts[0] != 'presentation' and
             (p.parts[0] not in ('screenshots', 'verification') or p.parts[1] in ('submission','jetson-v2'))]
    files.extend(p.relative_to(ROOT) for p in (ROOT / '.github/workflows').glob('*.yml') if p.is_file() and not p.is_symlink())
    required = {'README.md', 'INSTALLATION.md', 'ARCHITECTURE.md', 'HARDWARE.md', 'AI_MODELS.md',
                'API_DOCUMENTATION.md', 'SECURITY.md', 'CONTRIBUTING.md', 'TESTING.md', 'DEPLOYMENT.md',
                'EXISTING_WORK_DISCLOSURE.md', 'FINAL_UI_AUDIT.md', 'FINAL_WORKFLOW_TEST_RESULTS.md',
                'JETSON_CONNECTION_CHECKLIST.md', 'REMAINING_BLOCKERS.md', 'scripts/start-local.sh',
                'scripts/stop-local.sh', 'scripts/init-workspace.py', 'shared/CONTRACT_FREEZE.json',
                'admin-app/src/Diagnostics.tsx', 'backend/app/admin_diagnostics.py'}
    present = {p.as_posix() for p in files}
    missing = required - present
    if missing:
        raise ValueError('Missing submission files: ' + ', '.join(sorted(missing)))
    failures = legacy.preflight(files, legacy.verifier_module())
    if failures:
        raise ValueError('\n'.join(failures))
    return sorted(set(files)), links


def write(destination, paths):
    records = []
    with zipfile.ZipFile(destination, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for relative in paths:
            source = ROOT / relative
            if not source.is_file() or source.is_symlink():
                raise ValueError('Non-regular source: ' + str(relative))
            data = source.read_bytes()
            info = zipfile.ZipInfo('reinspect-ai/' + relative.as_posix(), date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (stat.S_IFREG | (0o755 if source.stat().st_mode & 0o111 else 0o644)) << 16
            archive.writestr(info, data)
            records.append({'path': relative.as_posix(), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
        archive.writestr('reinspect-ai/SUBMISSION_MANIFEST.json', json.dumps({
            'format_version': 1, 'physical_operation_enabled': False, 'files': records}, indent=2) + '\n')
    with zipfile.ZipFile(destination) as archive:
        if archive.testzip():
            raise ValueError('ZIP integrity failed: ' + destination.name)
        for record in records:
            data = archive.read('reinspect-ai/' + record['path'])
            if hashlib.sha256(data).hexdigest() != record['sha256']:
                raise ValueError('Manifest mismatch: ' + record['path'])
    digest = hashlib.sha256(destination.read_bytes()).hexdigest()
    destination.with_suffix('.zip.sha256').write_text(digest + '  ' + destination.name + '\n')
    return {'name': destination.name, 'files': len(records), 'bytes': destination.stat().st_size, 'sha256': digest}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=ROOT.parent)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    source, links = select()
    docs = [p for p in source if p.suffix == '.md' or p.parts[0] == 'docs' or
            p.parts[:2] in (('screenshots', 'submission'), ('screenshots', 'jetson-v2')) or p.parts[:2] in (('verification', 'submission'), ('verification', 'jetson-v2')) or
            p.name == '.env.example' or p.parts[0] == 'deployment']
    diagrams = [p for p in source if p.parts[:2] == ('docs', 'diagrams') or p.as_posix() == 'scripts/build-architecture-diagrams.py']
    submission = [p for p in source if p.parts[:2] == ('docs', 'submission')]
    groups = {'ReInspect-GitHub-Ready.zip': source, 'ReInspect-Documentation.zip': docs,
              'ReInspect-Architecture-Diagrams.zip': diagrams, 'ReInspect-Submission-Content.zip': submission}
    if args.dry_run:
        print(json.dumps({name: [p.as_posix() for p in paths] for name, paths in groups.items()}, indent=2))
        return
    args.output_dir.mkdir(parents=True, exist_ok=True)
    reports = [write(args.output_dir / name, paths) for name, paths in groups.items()]
    verifier = module('submission_verifier', 'verify-package.py')
    with zipfile.ZipFile(args.output_dir / 'ReInspect-GitHub-Ready.zip') as archive:
        failures, details = verifier.validate(archive)
    if failures:
        raise ValueError('\n'.join(failures))
    print(json.dumps({'archives': reports, 'source_validation': details, 'skipped_symlinks': links}, indent=2))


if __name__ == '__main__':
    main()
