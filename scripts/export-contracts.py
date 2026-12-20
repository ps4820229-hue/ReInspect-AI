from pathlib import Path
import json, sys, zipfile
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'backend'))
from app.contracts import InspectionEvent, RobotTelemetry, DeviceHealthTelemetry, MissionContract, VerificationContract, CameraServiceManifest
from app.mapping_contracts import ReadOnlyMap, ReadOnlyScan, ReadOnlyPose, MappingFootprint, MappingSnapshot
from app.control_contracts import ControlGrant, IsolatedCommissioning, ControlCommand, ControlStop, IsolatedControlState, HardwareControlStatus
from app.scheduling import ScheduleInput
from app.delivery import SupplyRequestInput, FleetEvent
from app.camera_contracts import CameraPolicy, CameraGrant, CameraFrame, CameraPublisherHeartbeat, CameraSDP, CameraEvidenceRequest, CameraEvidenceReceipt
out=root/'shared/contracts'
for name, model in [('inspection-event',InspectionEvent),('robot-telemetry',RobotTelemetry),('device-health-telemetry',DeviceHealthTelemetry),('mission',MissionContract),('verification',VerificationContract),('camera-service-manifest',CameraServiceManifest),('mapping-map',ReadOnlyMap),('mapping-scan',ReadOnlyScan),('mapping-pose',ReadOnlyPose),('mapping-footprint',MappingFootprint),('mapping-snapshot',MappingSnapshot),('control-grant',ControlGrant),('control-fixture-commissioning',IsolatedCommissioning),('control-command',ControlCommand),('control-stop',ControlStop),('control-state',IsolatedControlState),('hardware-control-status',HardwareControlStatus),('workflow-schedule',ScheduleInput),('supplies-request',SupplyRequestInput),('delivery-fleet-event',FleetEvent)]:
 schema=model.model_json_schema(); schema['$schema']='https://json-schema.org/draft/2020-12/schema'; schema['$id']='https://reinspect.local/contracts/v1/'+name+'.schema.json'
 (out/(name+'.schema.json')).write_text(json.dumps(schema,indent=2)+'\n')
for name, model in [('live-camera-policy',CameraPolicy),('live-camera-grant',CameraGrant),('live-camera-frame',CameraFrame),('live-camera-publisher-heartbeat',CameraPublisherHeartbeat),('live-camera-sdp',CameraSDP),('live-camera-evidence-request',CameraEvidenceRequest),('live-camera-evidence-receipt',CameraEvidenceReceipt)]:
 schema=model.model_json_schema(); schema['$schema']='https://json-schema.org/draft/2020-12/schema'; schema['$id']='https://reinspect.local/contracts/v1/'+name+'.schema.json'
 (out/(name+'.schema.json')).write_text(json.dumps(schema,indent=2)+'\n')
from app.integration_access_v2 import BindingInputV2, BindingUpdateV2
from app.integration_sensors_v2 import RawLidarScan, LocalizationReport
from app.passive_ai_v2 import PassiveObservationEventV2, PassiveEvidenceAssociationV2, PassiveSessionAuthorizationV2, PassiveReviewV2, PassiveBinaryMaskV2, PassiveAuthorizationReceiptV2, PassiveSessionReceiptV2, PassiveObservationReceiptV2, PassiveObservationIngestReceiptV2, PassiveObservationPageV2, PassiveEvidenceReceiptV2, PassiveEvidenceIngestReceiptV2
from app.camera_v2 import CameraFrameBatch, CameraFrameHistory
from app.hardware_inventory_v2 import HardwareRegistrationV2
versioned=out/'v2';versioned.mkdir(exist_ok=True)
for name,model in [('hardware-registration',HardwareRegistrationV2),('integration-binding',BindingInputV2),('integration-binding-update',BindingUpdateV2),('sensors-raw-lidar',RawLidarScan),('sensors-localization',LocalizationReport),('passive-observation-event',PassiveObservationEventV2),('passive-evidence-association',PassiveEvidenceAssociationV2),('passive-session-authorization',PassiveSessionAuthorizationV2),('passive-review',PassiveReviewV2),('passive-binary-mask',PassiveBinaryMaskV2),('camera-frame-batch',CameraFrameBatch),('camera-frame-history',CameraFrameHistory),('passive-authorization-receipt',PassiveAuthorizationReceiptV2),('passive-session-receipt',PassiveSessionReceiptV2),('passive-observation-receipt',PassiveObservationReceiptV2),('passive-observation-ingest-receipt',PassiveObservationIngestReceiptV2),('passive-observation-page',PassiveObservationPageV2),('passive-evidence-receipt',PassiveEvidenceReceiptV2),('passive-evidence-ingest-receipt',PassiveEvidenceIngestReceiptV2)]:
 schema=model.model_json_schema();schema['$schema']='https://json-schema.org/draft/2020-12/schema';schema['$id']='https://reinspect.local/contracts/v2/'+name+'.schema.json'
 (versioned/(name+'.schema.json')).write_text(json.dumps(schema,indent=2)+'\n')
(out/'websocket-events.json').write_text(json.dumps({'version':'1.0','endpoint':'/api/v1/ws','authentication':{'method':'first_message','message':{'token':'opaque session token returned by POST /api/v1/auth/login'},'timeout_seconds':5,'roles':['manager','resident','worker'],'origin':'Same origin; an unexpected Origin header is rejected.','notes':'Tokens are never placed in the URL. Residents receive only their own request invalidations; workers receive only their assigned task and inbox invalidations.'},'delivery':'Best effort invalidation. REST snapshot on connect/reconnect is authoritative.','events':{'ready':{'type':'ready','role':'manager|resident|worker'},'changed':{'type':'changed','resource':'property|requests|worker','at':'RFC3339'},'telemetry':{'type':'telemetry','data':'RobotTelemetry[] (manager only)'}}},indent=2)+'\n')
try:
 from app.main import app
 (out/'openapi.json').write_text(json.dumps(app.openapi(),indent=2)+'\n')
except ImportError:
 pass
with zipfile.ZipFile(root/'REINSPECT_SHARED_CONTRACT_V1.zip','w',zipfile.ZIP_DEFLATED) as z:
 for path in sorted(out.glob('*')):
  if path.is_file():z.write(path,'shared/contracts/'+path.name)
 for path in [root/'shared/fixtures/integration-context.json',root/'ai-integration/example-publisher.py']:
  z.write(path,str(path.relative_to(root)))
 if (root/'CODEX1_TELEMETRY_HANDOFF.md').is_file():
  z.write(root/'CODEX1_TELEMETRY_HANDOFF.md','CODEX1_TELEMETRY_HANDOFF.md')
 if (root/'CODEX1_MAPPING_HANDOFF.md').is_file():
  z.write(root/'CODEX1_MAPPING_HANDOFF.md','CODEX1_MAPPING_HANDOFF.md')
 for name in ['LIVE_CAMERA_ARCHITECTURE.md','JETSON_CAMERA_STREAM_CONTRACT.md','CAMERA_API_SPECIFICATION.md','ROBOT_CONTROL_INTEGRATION.md','JETSON_INTEGRATION_CONTRACT.md','CODEX1_ECOSYSTEM_HANDOFF.md','LIVE_MAPPING_ARCHITECTURE.md','MAP_STORAGE_AND_VERSIONING.md','RECURRING_MISSION_ENGINE.md','MATERIAL_TRANSPORTATION.md']:
  if (root/name).is_file():z.write(root/name,name)
print('Exported current contracts and REINSPECT_SHARED_CONTRACT_V1.zip')
