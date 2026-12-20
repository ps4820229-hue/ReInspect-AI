#!/usr/bin/env python3
"""Build the two independently runnable source handoff ZIPs from this project.

Run with --dry-run first to inspect the complete inclusion manifest. No application,
robot service, dependency installation or external publication is performed.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_ROOT = 'reinspect-ai'
RELEASE_NAMES = ('REINSPECT_MANAGER_PRODUCTION.zip', 'REINSPECT_COMPLETE_SOFTWARE_MANAGER_EDITION.zip')
SOURCE_DIRECTORIES = {
    'admin-app', 'manager-app', 'resident-app', 'worker-app', 'backend', 'shared', 'scripts', 'tests',
    'ai-integration', 'fleet-adapter', 'simulator', 'demo', 'docs', 'mobile',
    'screenshots', 'verification', 'presentation', 'integrations',
}
ROOT_FILES = {'.env.example', '.gitignore', 'package.json', 'package-lock.json',
              'tsconfig.json', 'LICENSE', 'LICENSE.txt', 'LICENSE.md', 'NOTICE',
              'REINSPECT_SHARED_CONTRACT_V1.zip'}
EXCLUDED_DIRECTORIES = {
    'node_modules', '.venv', 'venv', 'env', '.git', '.runtime', '__pycache__',
    '.pytest_cache', '.mypy_cache', '.ruff_cache', '.cache', '.vite',
    'coverage', 'htmlcov', 'test-results', 'playwright-report', '.reference',
    'map-library', 'private-maps', 'recovered-maps',
    'reference', 'references', '.recovery', 'recovery', 'original-industrial',
    'orbit-reference', 'original-orbit', 'tmp', 'temp', 'media', 'uploads', 'evidence',
}
EXCLUDED_SUFFIXES = {
    '.zip', '.tar', '.tgz', '.gz', '.7z', '.rar', '.pyc', '.pyo', '.log',
    '.pid', '.db', '.sqlite', '.sqlite3', '.pem', '.key', '.p12', '.pfx',
    '.tmp', '.temp', '.swp', '.swo', '.bak', '.orig', '.rej', '.mp4',
    '.webm', '.mov', '.avi', '.mkv', '.mp3', '.wav', '.ogg', '.flac',
    '.apk', '.exe', '.deb', '.dex', '.class', '.jks', '.keystore',
}
FIXED_TIMESTAMP = (1980, 1, 1, 0, 0, 0)


def verifier_module():
    spec = importlib.util.spec_from_file_location('reinspect_package_verifier', ROOT / 'scripts' / 'verify-package.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def skip_file(relative):
    # The generated shared contract handoff is the only approved nested archive.
    # Its exact root path is required by contract tests and checked by the verifier.
    if relative.as_posix() == 'REINSPECT_SHARED_CONTRACT_V1.zip':
        return False
    name = relative.name.lower()
    if name == '.env.example':
        return False
    if name.endswith('deployment-profile.json'):
        return True
    if name == '.env' or name.startswith('.env.'):
        return True
    if relative.parts[0]=='screenshots' and any(word in name for word in ('invitation','invite','qr','password','credential','token')):
        return True
    if ('credential' in name and relative.as_posix() not in {'scripts/receive-jetson-credentials.py','tests/test_receive_jetson_credentials.py'}) or name in {'.ds_store', 'thumbs.db', '.coverage'}:
        return True
    if name.endswith(('~', '.db-wal', '.db-shm', '.sqlite-wal', '.sqlite-shm', '.sqlite3-wal', '.sqlite3-shm')):
        return True
    if relative.suffix.lower() in EXCLUDED_SUFFIXES:
        return True
    return False


def collect_files():
    files, excluded, symlinks = [], [], []
    for directory, child_directories, filenames in os.walk(ROOT, followlinks=False):
        current = Path(directory)
        current_relative = current.relative_to(ROOT)
        kept = []
        for name in sorted(child_directories):
            child = current / name
            relative = child.relative_to(ROOT)
            if child.is_symlink():
                symlinks.append(relative.as_posix())
            elif name.lower() in EXCLUDED_DIRECTORIES or name.startswith('.') or (current == ROOT and name not in SOURCE_DIRECTORIES):
                excluded.append(relative.as_posix() + '/')
            else:
                kept.append(name)
        child_directories[:] = kept
        for name in sorted(filenames):
            path = current / name
            relative = path.relative_to(ROOT)
            if path.is_symlink():
                symlinks.append(relative.as_posix())
                continue
            if not path.is_file():
                excluded.append(relative.as_posix())
                continue
            root_document = current == ROOT and (name in ROOT_FILES or path.suffix.lower() == '.md')
            allowed_nested = current != ROOT and current_relative.parts[0] in SOURCE_DIRECTORIES
            if not (root_document or allowed_nested) or skip_file(relative):
                excluded.append(relative.as_posix())
                continue
            files.append(relative)
    return sorted(files, key=lambda path: path.as_posix()), sorted(excluded), sorted(symlinks)


def preflight(files, verifier):
    present = {path.as_posix() for path in files}
    failures = ['Required file missing or excluded: ' + name for name in sorted(verifier.REQUIRED - present)]
    for app in ('admin-app', 'manager-app', 'resident-app', 'worker-app'):
        for suffix in ('.js', '.css', '.woff2'):
            if not any(name.startswith(app + '/dist/assets/') and name.endswith(suffix) for name in present):
                failures.append('Built ' + suffix + ' assets missing: ' + app)
    for relative in files:
        source = ROOT / relative
        if not source.is_file() or source.is_symlink():
            failures.append('Source is no longer a regular file: ' + relative.as_posix())
    return failures


def file_digest(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def zip_info(name, executable=False):
    info = zipfile.ZipInfo(ARCHIVE_ROOT + '/' + name, date_time=FIXED_TIMESTAMP)
    info.create_system = 3
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = (stat.S_IFREG | (0o755 if executable else 0o644)) << 16
    return info


def write_archive(destination, files):
    manifest = []
    with zipfile.ZipFile(destination, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for relative in files:
            path = ROOT / relative
            if path.is_symlink() or not path.is_file():
                raise RuntimeError('Source changed during packaging: ' + relative.as_posix())
            digest = hashlib.sha256()
            size = 0
            info = zip_info(relative.as_posix(), bool(path.stat().st_mode & 0o111))
            with path.open('rb') as source, archive.open(info, 'w') as output:
                for chunk in iter(lambda: source.read(1024 * 1024), b''):
                    output.write(chunk)
                    digest.update(chunk)
                    size += len(chunk)
            manifest.append({'path': relative.as_posix(), 'bytes': size, 'sha256': digest.hexdigest()})
        archive.writestr(zip_info('RELEASE_MANIFEST.json'), json.dumps({
            'format_version': 1, 'archive_root': ARCHIVE_ROOT,
            'mode': 'separate-clean-manager-and-development-workspaces', 'physical_dispatch_enabled': False,
            'files': manifest,
        }, indent=2, sort_keys=True) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true', help='Print the complete file manifest without writing ZIPs')
    parser.add_argument('--name', default=None, help='Write one explicitly named source ZIP instead of the historical manager pair')
    parser.add_argument('--output-dir', type=Path, default=ROOT.parent, help='Destination for both ZIPs (default: project parent)')
    parser.add_argument('--manifest', type=Path, help='Optionally save the dry-run or release JSON report')
    args = parser.parse_args()
    global RELEASE_NAMES
    if args.name:
        if Path(args.name).name!=args.name or not args.name.endswith('.zip'):parser.error('Use a ZIP filename without directories')
        RELEASE_NAMES=(args.name,)
    verifier = verifier_module()
    files, excluded, symlinks = collect_files()
    failures = preflight(files, verifier)
    summary = {
        'dry_run': args.dry_run, 'archive_root': ARCHIVE_ROOT + '/',
        'files': len(files), 'expanded_bytes': sum((ROOT / path).stat().st_size for path in files),
        'outputs': [str(args.output_dir / name) for name in RELEASE_NAMES],
        'included': [path.as_posix() for path in files],
        'excluded': excluded, 'skipped_symlinks': symlinks,
        'preflight_passed': not failures, 'failures': failures,
    }
    if not args.dry_run and not failures:
        args.output_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.reinspect-release-', dir=args.output_dir) as folder:
            first = Path(folder) / RELEASE_NAMES[0]
            write_archive(first, files)
            with zipfile.ZipFile(first) as archive:
                validation_failures, validation_summary = verifier.validate(archive)
                corrupt = archive.testzip()
            if corrupt:
                validation_failures.append('ZIP integrity check failed: ' + corrupt)
            if validation_failures:
                raise RuntimeError('Release was not published: ' + '; '.join(validation_failures))
            digest = file_digest(first)
            for name in RELEASE_NAMES[1:]:
                second = Path(folder) / name
                shutil.copyfile(first, second)
                if digest != file_digest(second):raise RuntimeError('Release copies do not match; neither was published')
            summary['validation'] = validation_summary
            summary['sha256'] = digest
            summary['archive_bytes'] = first.stat().st_size
            for name in RELEASE_NAMES:
                os.replace(Path(folder) / name, args.output_dir / name)
    result = json.dumps(summary, indent=2) + '\n'
    if args.manifest:
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        args.manifest.write_text(result, encoding='utf-8')
    print(result, end='')
    return 1 if failures else 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, RuntimeError, zipfile.BadZipFile) as error:
        print(json.dumps({'published': False, 'error': str(error)}, indent=2), file=sys.stderr)
        sys.exit(1)
