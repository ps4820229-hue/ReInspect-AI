#!/usr/bin/env python3
"""Read-only source ZIP validation; never extracts, imports or executes a package."""
import argparse
import io
import json
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import zipfile


REQUIRED = {
    'MAPPING_NAVIGATION_AUDIT.md','MISSION_MANAGEMENT_RESULTS.md','CODEX1_MAPPING_UI_REQUIREMENTS.md',
    'MAPPING_INTEGRATION_CONTRACT.json','FINAL_INTEGRATION_GAPS.md',
    'backend/app/mapping_v2.py','backend/app/navigation_planning.py','shared/ui/NavigationPlanning.tsx',
    'admin-app/src/MapAnnotations.tsx','admin-app/src/MapTelemetryScene.tsx',
    'shared/contracts/mapping-integration-v2.schema.json','tests/test_navigation_planning.py','tests/test_mapping_v2.py',
    'LIVE_CAMERA_ARCHITECTURE.md', 'JETSON_CAMERA_STREAM_CONTRACT.md',
    'CAMERA_API_SPECIFICATION.md', 'CAMERA_ACCESS_TEST_RESULTS.md',
    'backend/app/camera_api.py', 'shared/ui/LiveCameraViewer.tsx',
    'backend/app/camera_contracts.py', 'shared/ui/live-camera.css',
    'shared/ui/cameraState.mjs', 'tests/test_camera_access.py', 'tests/camera-state.test.mjs',
    'shared/contracts/live-camera-publisher-heartbeat.schema.json',
    'shared/contracts/live-camera-frame.schema.json',
    'integrations/camera-publisher/README.md', 'integrations/camera-publisher/publisher.py',
    'integrations/camera-publisher/shared_pipeline.py', 'integrations/camera-publisher/aiortc_peer.py',
    'integrations/camera-publisher/webrtc_track.py', 'integrations/camera-publisher/requirements-webrtc.txt',
    'integrations/camera-publisher/tests/test_webrtc_loopback.py', 'scripts/package-camera-handoff.py',
    'COMPLETE_FEATURE_MATRIX.md', 'CROSS_DASHBOARD_AUDIT.md', 'MISSING_FUNCTIONS.md',
    'ROBOT_CONTROL_INTEGRATION.md', 'LIVE_MAPPING_ARCHITECTURE.md', 'MAP_STORAGE_AND_VERSIONING.md',
    'RECURRING_MISSION_ENGINE.md', 'MATERIAL_TRANSPORTATION.md', 'JETSON_INTEGRATION_CONTRACT.md',
    'FINAL_REMAINING_ISSUES.md', 'CODEX1_ECOSYSTEM_HANDOFF.md',
    'backend/app/control.py', 'backend/app/control_api.py', 'backend/app/control_contracts.py',
    'backend/app/control_lock.py', 'backend/app/ecosystem_api.py', 'backend/app/scheduling.py', 'backend/app/map_storage.py',
    'backend/alembic/versions/c126d1900011_mapping_storage.py',
    'backend/alembic/versions/c126d1900012_workflow_schedules.py',
    'admin-app/src/RobotControl.tsx', 'admin-app/src/MapTools.tsx', 'admin-app/src/Configuration.tsx',
    'shared/contracts/mapping-snapshot.schema.json', 'shared/contracts/control-command.schema.json',
    'shared/contracts/workflow-schedule.schema.json', 'shared/contracts/supplies-request.schema.json',
    'shared/contracts/delivery-fleet-event.schema.json',
    'ADMIN_IMPLEMENTATION.md', 'ADMIN_TEST_RESULTS.md', 'CODEX1_MAPPING_HANDOFF.md',
    'admin-app/src/main.tsx', 'admin-app/dist/index.html',
    'backend/app/admin_api.py', 'backend/app/admin_models.py', 'backend/app/mapping.py',
    'scripts/provision-admin.py',
    'CODEX1_TELEMETRY_HANDOFF.md', 'FINAL_MASTER_HANDOFF.md', 'COMPLETE_FEATURE_AUDIT.md',
    'TYPOGRAPHY_AND_LAYOUT_REPORT.md','CROSS_APPLICATION_INTEGRATION.md','ADMIN_STATUS.md',
    'MATERIAL_DELIVERY_STATUS.md','END_TO_END_TEST_RESULTS.md','WORKER_TEST_RESULTS.md',
    'backend/app/delivery.py','backend/app/device_telemetry.py','scripts/start-reinspect.sh',
    'backend/alembic/versions/c126d1900009_membership_access_policy.py',
    'README.md', 'INSTALLATION.md', 'ARCHITECTURE.md', 'API_DOCUMENTATION.md',
    'DATABASE_SCHEMA.md', 'FLEET_INTEGRATION.md', 'AI_INTEGRATION.md',
    'SIMULATOR_GUIDE.md', 'HARDWARE_COMMISSIONING.md', '.env.example',
    'package.json', 'package-lock.json', 'tsconfig.json',
    'REINSPECT_SHARED_CONTRACT_V1.zip',
    'manager-app/src/main.tsx', 'manager-app/dist/index.html',
    'resident-app/src/main.tsx', 'resident-app/dist/index.html',
    'worker-app/src/main.tsx', 'worker-app/dist/index.html',
    'backend/app/worker_access.py', 'backend/app/worker_api.py', 'backend/app/worker_services.py',
    'backend/alembic/versions/c126d1900005_worker_workflows.py',
    'backend/requirements-lock.txt', 'backend/alembic.ini',
    'backend/alembic/versions/c126d1900003_manager_workspace.py',
    'backend/app/manager_api.py', 'backend/app/workspace.py', 'backend/app/bootstrap_production.py',
    'scripts/start-manager.sh', 'scripts/stop-manager.sh',
    'manager-app/src/ProductionManager.tsx', 'manager-app/src/ProductionMap.tsx',
    'manager-app/src/ProductionRobots.tsx', 'manager-app/src/ProductionViews.tsx',
    'manager-app/src/production-manager.css',
    'MANAGER_UI_AUDIT.md', 'MANAGER_UI_CHANGELOG.md', 'PRODUCTION_READINESS.md',
    'HARDWARE_INTEGRATION_CONTRACT.md', 'MANAGER_FEATURE_MATRIX.md', 'MANAGER_TEST_RESULTS.md',
    'shared/contracts/camera-service-manifest.schema.json', 'shared/contracts/MANAGER_CAMERA_HANDOFF.md',
    'backend/alembic/versions/53ee9d14debc_initial_relational_property_and_.py',
    'backend/alembic/versions/682c20170544_prevent_duplicate_active_issues.py',
    'backend/app/main.py', 'backend/app/settings_api.py', 'backend/app/models.py',
    'backend/app/services.py', 'backend/app/contracts.py', 'backend/app/seed.py',
    'backend/app/db.py', 'backend/app/security.py', 'backend/app/geometry.py',
    'backend/app/simulation.py', 'backend/app/adapters.py',
    'scripts/setup.sh', 'scripts/start-demo.sh', 'scripts/stop-demo.sh',
    'scripts/manage.py', 'scripts/export-contracts.py', 'scripts/demo-logins.sh',
    'scripts/verify-package.py',
    'shared/contracts/openapi.json', 'shared/contracts/inspection-event.schema.json',
    'shared/contracts/robot-telemetry.schema.json', 'shared/contracts/mission.schema.json',
    'shared/contracts/verification.schema.json', 'shared/contracts/websocket-events.json',
    'shared/contracts/integration-guide.md', 'shared/fixtures/integration-context.json',
    'ai-integration/example-publisher.py', 'tests/test_system.py',
}
REQUIRED.update({
    'CODEX1_CONNECTION_REPLY.md', 'docs/JETSON_INTEGRATION_V2.md', 'docs/JETSON_INTEGRATION_V2_TEST_RESULTS.md',
    'backend/app/camera_v2.py', 'backend/app/integration_access_v2.py', 'backend/app/integration_sensors_v2.py',
    'backend/app/integration_models_v2.py', 'backend/app/passive_ai_v2.py', 'backend/app/hardware_inventory_v2.py',
    'backend/alembic/versions/c126d2000013_integration_bindings.py',
    'backend/alembic/versions/c126d2000014_sensor_reports_v2.py',
    'backend/alembic/versions/c126d2000015_passive_inspections_v2.py',
    'shared/contracts/v2/camera-frame-batch.schema.json', 'shared/contracts/v2/hardware-registration.schema.json',
    'shared/contracts/v2/sensors-raw-lidar.schema.json', 'shared/contracts/v2/sensors-localization.schema.json',
    'shared/contracts/v2/passive-observation-event.schema.json', 'shared/contracts/v2/passive-evidence-association.schema.json',
    'shared/contracts/compatibility/openapi-before-v2.json', 'shared/contracts/compatibility/freeze-before-v2.json',
    'shared/ui/LiveSensors.tsx', 'shared/ui/UncommissionedInventory.tsx',
    'admin-app/src/IntegrationAccess.tsx', 'admin-app/src/integration-access.css',
    'manager-app/src/PassiveInspections.tsx', 'manager-app/src/passive-inspections.css',
    'scripts/private-tls-proxy.py', 'scripts/manage-private-transport.py', 'scripts/activate-jetson-tunnel.sh',
    'scripts/receive-jetson-credentials.py', 'scripts/package-jetson-handoff.py',
    'tests/test_receive_jetson_credentials.py', 'tests/test_jetson_contract_compatibility.py',
    'tests/test_jetson_migrations_v2.py', 'tests/test_hardware_inventory_v2.py',
    'docs/jetson-connection/public/reinspect-integration-ca.crt', 'docs/jetson-connection/public/known_hosts',
    'docs/jetson-connection/deployment-receipt.json',
})
PROHIBITED_PARTS = {
    'node_modules', '.venv', 'venv', '__pycache__', '.pytest_cache', '.git',
    '.runtime', '.runtime-production', 'reference', 'references', 'recovery', '.recovery',
    'map-library', 'private-maps', 'recovered-maps',
    'original-industrial', 'orbit-reference',
}
RUNTIME_PREFIXES = ('backend/', 'integrations/', 'admin-app/', 'manager-app/', 'resident-app/', 'worker-app/', 'shared/',
                    'scripts/', 'demo/', 'ai-integration/', 'tests/')
TEXT_SUFFIXES = {'.py', '.ts', '.tsx', '.js', '.mjs', '.cjs', '.sh', '.json',
                 '.html', '.css', '.ini', '.toml', '.yaml', '.yml'}
PRIVATE_ABSOLUTE = re.compile(r"/(?:home|Users|root|mnt|media)/[^\s'\"<>`]+|[A-Za-z]:\\(?:Users|Documents and Settings)\\")


def logical_files(infos):
    """Accept either project-relative names or one enclosing project folder."""
    names = [i.filename for i in infos if not i.is_dir()]
    prefix = ''
    if names and all('/' in name for name in names):
        first = names[0].split('/', 1)[0] + '/'
        if all(name.startswith(first) for name in names):
            prefix = first
    return {i.filename[len(prefix):]: i for i in infos if not i.is_dir()}


PUBLIC_OMISSIONS = {
    'scripts/activate-jetson-tunnel.sh', 'tests/test_jetson_tunnel_activation.py',
    'docs/jetson-connection/public/reinspect-integration-ca.crt',
    'docs/jetson-connection/public/known_hosts',
    'docs/jetson-connection/deployment-receipt.json',
}

# These additions belong to the current public workflow-audit release. Keep
# legacy operator/handoff validation compatible with its existing requirements.
PUBLIC_REQUIRED = {
    'COMPLETE_WORKFLOW_AUDIT.md', 'ROLE_PERMISSION_MATRIX.md',
    'CROSS_DASHBOARD_TEST_RESULTS.md', 'REMAINING_FUNCTIONAL_GAPS.md',
    'FINAL_RELEASE_CHECKLIST.md',
    'backend/app/inspection_maintenance.py',
    'manager-app/src/InspectionMaintenance.tsx',
    'shared/ui/CameraGrantControls.tsx', 'shared/ui/OperationalInbox.tsx',
    'resident-app/src/InboxListTools.tsx',
    'tests/test_operational_workflow_audit.py',
}


def validate(archive, public=False):
    failures = []
    infos = archive.infolist()
    if len(infos) > 20000:
        return ['Archive has more than 20,000 entries'], {}
    if sum(i.file_size for i in infos) > 1024*1024*1024:
        return ['Expanded package exceeds the 1 GiB review limit'], {}
    raw_names = [i.filename for i in infos]
    if len(set(raw_names)) != len(raw_names):
        failures.append('Duplicate ZIP entry names')
    for info in infos:
        name = info.filename
        parts = PurePosixPath(name).parts
        if name.startswith('/') or '\\' in name or '..' in parts or re.match(r'^[A-Za-z]:', name):
            failures.append('Unsafe archive path: ' + name)
        if stat.S_ISLNK(info.external_attr >> 16):
            failures.append('Symlink entry is not permitted: ' + name)
        lowered = {part.lower() for part in parts}
        if lowered & PROHIBITED_PARTS:
            failures.append('Prohibited generated/private/reference directory: ' + name)
        base = parts[-1].lower() if parts else ''
        if base == '.env' or base.startswith('.env.') and base != '.env.example':
            failures.append('Private environment file: ' + name)
        if base in {'credentials.json', 'server.log', 'server.pid'} or base.endswith(('.pyc', '.pyo', '.db', '.sqlite', '.sqlite3', '.db-wal', '.db-shm', '.pem', '.key')):
            failures.append('Private/runtime/generated file: ' + name)
        if base.endswith(('.zip', '.tar', '.tgz', '.gz', '.7z')) and base != 'reinspect_shared_contract_v1.zip':
            failures.append('Unexpected nested archive: ' + name)
    files = logical_files(infos)
    required = (REQUIRED - PUBLIC_OMISSIONS) | PUBLIC_REQUIRED if public else REQUIRED
    for name in sorted(required - set(files)):
        failures.append('Required file missing: ' + name)
    if public:
        for name in files:
            if name.startswith('docs/jetson-connection/public/') or name in PUBLIC_OMISSIONS:
                failures.append('Operator-specific deployment material in public release: ' + name)
        if 'PUBLIC_RELEASE.json' not in files:
            failures.append('Public distribution profile declaration missing')
    for application in ('admin-app', 'manager-app', 'resident-app', 'worker-app'):
        if not any(name.startswith(application+'/dist/assets/') and name.endswith('.js') for name in files):
            failures.append('Built JavaScript missing: ' + application)
        if not any(name.startswith(application+'/dist/assets/') and name.endswith('.css') for name in files):
            failures.append('Built CSS missing: ' + application)
        if not any(name.startswith(application+'/dist/assets/') and name.endswith('.woff2') for name in files):
            failures.append('Built local font assets missing: ' + application)
    for font in ('jakarta-400.woff2','jakarta-500.woff2','jakarta-600.woff2','jakarta-700.woff2',
                 'mono-400.woff2','mono-500.woff2','mono-600.woff2','mono-700.woff2'):
        if 'shared/ui/fonts/'+font not in files:
            failures.append('Bundled shared font source missing: '+font)
    if not any(name.startswith('shared/ui/') and name.endswith('.tsx') for name in files):
        failures.append('Shared UI component sources missing')
    for name, info in files.items():
        if name.startswith(RUNTIME_PREFIXES) and Path(name).suffix in TEXT_SUFFIXES:
            if info.file_size > 20*1024*1024:
                failures.append('Runtime text file exceeds review limit: ' + name)
                continue
            try:
                content = archive.read(info).decode('utf-8')
            except UnicodeDecodeError:
                failures.append('Runtime text is not UTF-8: ' + name)
                continue
            if PRIVATE_ABSOLUTE.search(content):
                failures.append('Machine-specific absolute path in runtime/source: ' + name)
    for name in ('package.json', 'package-lock.json', 'shared/contracts/openapi.json', 'shared/contracts/inspection-event.schema.json'):
        if name in files:
            try:
                json.loads(archive.read(files[name]))
            except (ValueError, UnicodeDecodeError):
                failures.append('Invalid JSON: ' + name)
    contract_name='REINSPECT_SHARED_CONTRACT_V1.zip'
    if contract_name in files:
        if files[contract_name].file_size > 20*1024*1024:
            failures.append('Shared contract ZIP exceeds review limit')
        else:
            try:
                with zipfile.ZipFile(io.BytesIO(archive.read(files[contract_name]))) as contract:
                    members=contract.namelist()
                    expected={'shared/contracts/openapi.json','shared/contracts/inspection-event.schema.json',
                              'shared/contracts/integration-guide.md','shared/fixtures/integration-context.json',
                              'ai-integration/example-publisher.py'}
                    if not expected.issubset(members):failures.append('Shared contract ZIP is missing integration material')
                    for member in members:
                        parts=PurePosixPath(member).parts
                        if member.startswith('/') or '\\' in member or '..' in parts or any(p.lower() in PROHIBITED_PARTS for p in parts):
                            failures.append('Unsafe/private path inside shared contract ZIP: '+member)
                        if parts and (parts[-1].lower() in {'credentials.json','.env'} or Path(member).suffix.lower() in {'.db','.pem','.key'}):
                            failures.append('Private file inside shared contract ZIP: '+member)
            except (zipfile.BadZipFile,RuntimeError):
                failures.append('Shared contract ZIP is invalid')
    return failures, {'files': len(files), 'expanded_bytes': sum(i.file_size for i in infos),
                      'required_files': len(required), 'profile': 'public' if public else 'operator',
                      'extracts_or_executes': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path, help='Complete ReInspect source ZIP to inspect')
    parser.add_argument('--profile', choices=('operator', 'public'), default='operator')
    args = parser.parse_args()
    try:
        with zipfile.ZipFile(args.archive) as archive:
            failures, summary = validate(archive, public=args.profile == 'public')
    except (OSError, zipfile.BadZipFile, RuntimeError) as exc:
        print(json.dumps({'valid': False, 'error': str(exc)}, indent=2))
        return 1
    print(json.dumps({'valid': not failures, **summary, 'failures': failures}, indent=2))
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
