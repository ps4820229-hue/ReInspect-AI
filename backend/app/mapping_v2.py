"""Additive mapping preparation, versioned annotations and inbound-only telemetry.

No ROS connection, motor transport, commissioning approval or physical action is
implemented here. Existing v1 import/publication and immutable bundles are reused.
"""
import hashlib
import json
import math
from datetime import datetime, timezone
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import AwareDatetime, Field, model_validator
from sqlalchemy import select, update
from .admin_api import (Input, Revision, GridVertex, inside_polygon, validate_zones,
                        exact_revision, draft, store_map, prepare_mapping_session,
                        MappingSessionCreate, session_view, mapping_status)
from .admin_models import AdminMapVersion, MappingSession
from .db import get_db, now, uid
from .models import Building, Floor, Property, Robot, ManagementRecord
from .security import admin, integrator, record, scope, properties
from .services import audit
from .mapping import cell_center, MapFormatError
from .mapping_contracts import MapGrid, PoseData, FrameAlignmentProof, MappingFootprint
from .integration_access_v2 import integration_device

router = APIRouter(prefix='/api/v2', tags=['Versioned mapping configuration'])
POINT_KINDS = {'charging', 'parking', 'inspection', 'pickup', 'delivery'}
AREA_KINDS = {'corridor', 'room', 'restricted', 'no_entry', 'reduced_speed'}

class Annotation(Input):
    id: str | None = Field(default=None, min_length=1, max_length=100)
    name: str = Field(min_length=2, max_length=100)
    kind: Literal['charging','parking','inspection','pickup','delivery','corridor','room','restricted','no_entry','reduced_speed']
    col: int | None = Field(default=None, ge=0, strict=True)
    row: int | None = Field(default=None, ge=0, strict=True)
    yaw: float | None = Field(default=None, ge=-math.pi, le=math.pi, strict=True)
    vertices: list[GridVertex] | None = Field(default=None, min_length=3, max_length=100)
    speed_limit_mps: float | None = Field(default=None, gt=0, le=2, strict=True)

    @model_validator(mode='after')
    def geometry_type(self):
        if len(self.name.strip()) < 2: raise ValueError('Enter an annotation name')
        if self.kind in POINT_KINDS:
            if self.col is None or self.row is None or self.yaw is None or self.vertices is not None:
                raise ValueError('A waypoint requires a cell and orientation, without area vertices')
        elif self.vertices is None or any(v is not None for v in (self.col,self.row,self.yaw)):
            raise ValueError('An area requires polygon vertices, without a point pose')
        if (self.kind == 'reduced_speed') != (self.speed_limit_mps is not None):
            raise ValueError('Only a reduced-speed area requires a configured speed limit')
        return self

class AnnotationUpdate(Revision):
    annotations: list[Annotation] = Field(max_length=500)

def annotation_view(m):
    points = {p['id']:p for p in m.points}
    return [{**a, 'checkpoint_id':points.get(a.get('point_id'),{}).get('checkpoint_id'),
             'navigation_enforced':False} for a in m.geometry.get('annotations',[])]

def annotations_response(m):
    return {'schema_version':'2.0','map_version_id':m.id,'map_id':m.map_id,
            'map_revision':m.map_revision,'revision':m.revision,
            'annotations':annotation_view(m),'navigation_enforced':False,
            'physical_execution_enabled':False}

@router.get('/admin/maps/{id}/annotations')
def get_annotations(id:str,user=Depends(admin),db=Depends(get_db)):
    return annotations_response(record(db,AdminMapVersion,id,user))

@router.put('/admin/maps/{id}/annotations')
def save_annotations(id:str,data:AnnotationUpdate,user=Depends(admin),db=Depends(get_db)):
    m=record(db,AdminMapVersion,id,user);draft(m);exact_revision(m,data.revision)
    previous={a['id']:a for a in m.geometry.get('annotations',[])}
    names=set();seen=set();out=[];point_ids={a.get('point_id') for a in previous.values()}
    points=[p for p in m.points if p['id'] not in point_ids]
    cells={(p['col'],p['row']) for p in points}
    point_names={p['name'].strip().casefold() for p in points}
    # Validate each polygon independently using the existing self-intersection,
    # bounds, known-cell and nonzero-area validation without inventing geometry.
    for a in data.annotations:
        aid=a.id or uid('annotation-');name=a.name.strip()
        if a.id and a.id not in previous:raise HTTPException(422,'Unknown annotation identity; omit id for a new annotation')
        if aid in seen or name.casefold() in names:raise HTTPException(422,'Annotation names and identities must be unique')
        value={'id':aid,'name':name,'kind':a.kind,'map_version_id':m.id,'map_revision':m.map_revision}
        if a.kind in POINT_KINDS:
            try:x,y=cell_center(m.geometry,a.col,a.row)
            except MapFormatError as exc:raise HTTPException(422,str(exc)) from exc
            if m.geometry['cells'][a.row*m.geometry['width']+a.col] != 0:
                raise HTTPException(422,'Choose a known free cell for a waypoint')
            if (a.col,a.row) in cells or name.casefold() in point_names:
                raise HTTPException(422,'Waypoints must have unique free cells and names across this map')
            pid=previous.get(aid,{}).get('point_id') or uid('point-')
            value.update(col=a.col,row=a.row,yaw=a.yaw,x=x,y=y,point_id=pid)
            points.append({'id':pid,'name':name,'col':a.col,'row':a.row,'yaw':a.yaw,'x':x,'y':y,
                           'type':'checkpoint' if a.kind=='inspection' else 'station'})
            cells.add((a.col,a.row));point_names.add(name.casefold())
        else:
            from .admin_api import MapZone
            zone=validate_zones(m,[MapZone(name=name,vertices=a.vertices)])[0]
            value.update(vertices=zone['vertices'],polygon=zone['polygon'])
            if a.speed_limit_mps is not None:value['speed_limit_mps']=a.speed_limit_mps
        seen.add(aid);names.add(name.casefold());out.append(value)
    forbidden=[a for a in out if a['kind'] in ('restricted','no_entry')]
    existing_zones=m.geometry.get('restricted_zones',[])
    for p in points:
        if any(inside_polygon((p['col'],p['row']),[(v['col'],v['row']) for v in a['vertices']]) for a in forbidden+existing_zones):
            raise HTTPException(422,'Waypoints cannot be configured inside a restricted or no-entry area')
    m.geometry={**m.geometry,'annotations':out};m.points=points;m.revision+=1
    db.flush();store_map(m)
    audit(db,m.property_id,user.id,'admin.map.annotations_saved',m.id,{'count':len(out),'navigation_enforced':False})
    return annotations_response(m)

class NamedSession(MappingSessionCreate):
    name:str|None=Field(default=None,min_length=2,max_length=160)

def named_session_view(db,s):
    meta=db.scalar(select(ManagementRecord).where(ManagementRecord.kind=='mapping_session_name',ManagementRecord.subject_id==s.id))
    m=db.get(AdminMapVersion,s.map_version_id) if s.map_version_id else None
    return {**session_view(s),'name':meta.payload['name'] if meta else (m.name if m else 'Unnamed mapping session'),
            'schema_version':'2.0','source_robot_id':s.robot_id}

@router.get('/admin/mapping/sessions')
def named_sessions(user=Depends(admin),db=Depends(get_db)):
    return [named_session_view(db,s) for s in db.scalars(select(MappingSession).where(MappingSession.property_id.in_(properties(db,user))).order_by(MappingSession.created_at.desc()))]

@router.post('/admin/mapping/sessions',status_code=201)
def prepare_named_session(data:NamedSession,user=Depends(admin),db=Depends(get_db)):
    floor=record(db,Floor,data.floor_id,user)
    building=db.get(Building,floor.building_id);prop=db.get(Property,floor.property_id)
    name=data.name.strip() if data.name is not None else '_'.join((prop.name,building.name,floor.name,'v1')).replace(' ','_')[:160]
    if len(name)<2:raise HTTPException(422,'Enter a map name')
    existing=prepare_mapping_session(MappingSessionCreate(**data.model_dump(exclude={'name'})),user,db)
    s=db.get(MappingSession,existing['id'])
    db.add(ManagementRecord(property_id=s.property_id,kind='mapping_session_name',subject_id=s.id,payload={'name':name,'source_robot_id':s.robot_id}))
    db.flush();return named_session_view(db,s)

class MappingMapPacket(Input):
    kind:Literal['map']
    grid_order:Literal['top_left_row_major']='top_left_row_major'
    data:MapGrid
class MappingPosePacket(Input):
    kind:Literal['pose']
    data:PoseData
class MappingTelemetry(Input):
    schema_version:Literal['2.0']='2.0'
    event_id:str=Field(min_length=1,max_length=100)
    property_id:str=Field(min_length=1,max_length=100)
    floor_id:str=Field(min_length=1,max_length=100)
    robot_id:str=Field(min_length=1,max_length=100)
    device_id:str=Field(min_length=1,max_length=100)
    map_version_id:str=Field(min_length=1,max_length=100)
    frame_id:Literal['map']='map'
    captured_at:AwareDatetime
    measurement:Annotated[MappingMapPacket|MappingPosePacket,Field(discriminator='kind')]
    frame_alignment_proof:FrameAlignmentProof|None=None
    footprint:MappingFootprint|None=None
    @model_validator(mode='after')
    def footprint_binding(self):
        if self.footprint and self.footprint.robot_id!=self.robot_id:raise ValueError('Footprint robot mismatch')
        return self

@router.post('/integrations/mapping/telemetry',status_code=201)
def ingest_mapping(data:MappingTelemetry,user=Depends(integrator),db=Depends(get_db)):
    binding=integration_device(db,user,data.property_id,data.robot_id,data.device_id,'mapping_telemetry')
    m=db.get(AdminMapVersion,data.map_version_id);robot=db.get(Robot,data.robot_id)
    if not m or m.property_id!=data.property_id or m.floor_id!=data.floor_id or robot.floor_id!=data.floor_id or m.status=='archived':
        raise HTTPException(422,'Mapping telemetry must match the registered robot and available map version')
    if data.measurement.kind=='map':
        grid=data.measurement.data
        if any(getattr(grid,k)!=m.geometry[k] for k in ('width','height','resolution')) or list(grid.origin)!=m.geometry['origin']:
            raise HTTPException(422,'Grid dimensions, origin and resolution must match the declared immutable map version')
    payload=data.model_dump(mode='json');payload['captured_at']=data.captured_at.astimezone(timezone.utc).isoformat()
    digest=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    kind=data.measurement.kind
    row=db.scalar(select(ManagementRecord).where(ManagementRecord.property_id==data.property_id,ManagementRecord.kind=='mapping_live_'+kind,ManagementRecord.subject_id==data.robot_id))
    if row and row.payload['event_id']==data.event_id:
        if row.payload['fingerprint']!=digest:raise HTTPException(409,'Mapping event ID reused with different content')
        return {'schema_version':'2.0','created':False,'received_at':row.updated_at,'physical_execution_enabled':False}
    age=(datetime.now(timezone.utc)-data.captured_at).total_seconds()
    if not -5<=age<=60:raise HTTPException(422,'Mapping sample must have a recent verified capture timestamp')
    if row and row.payload['captured_at']>=payload['captured_at']:
        raise HTTPException(409,'An older mapping sample cannot replace the latest measurement')
    if data.frame_alignment_proof and abs((data.captured_at-data.frame_alignment_proof.transform_captured_at).total_seconds())>2:
        raise HTTPException(422,'Frame alignment proof must be contemporaneous with this sample')
    value={**payload,'fingerprint':digest,'binding_id':binding.id,'received_at':now()}
    if row:row.payload=value;row.updated_at=value['received_at']
    else:db.add(ManagementRecord(property_id=data.property_id,kind='mapping_live_'+kind,subject_id=data.robot_id,payload=value,updated_at=value['received_at']))
    db.flush()
    return {'schema_version':'2.0','created':True,'received_at':value['received_at'],'physical_execution_enabled':False}

@router.get('/admin/mapping/status')
def live_mapping_status(robot_id:str|None=None,user=Depends(admin),db=Depends(get_db)):
    empty=mapping_status(user,db)
    if not robot_id:return empty
    robot=record(db,Robot,robot_id,user)
    rows=list(db.scalars(select(ManagementRecord).where(ManagementRecord.property_id==robot.property_id,ManagementRecord.subject_id==robot.id,ManagementRecord.kind.in_(['mapping_live_map','mapping_live_pose']))))
    if not rows:return {**empty,'robot_id':None,'reason':'No qualified occupancy grid or map-frame pose has been received for this robot.'}
    from .integration_access_v2 import IntegrationDeviceBindingV2
    qualified=[]
    for row in rows:
        p=row.payload;b=db.get(IntegrationDeviceBindingV2,p['binding_id'])
        if not b or not b.active or b.expires_at<=now() or 'mapping_telemetry' not in b.capabilities:continue
        from .models import User
        principal=db.get(User,b.integration_user_id)
        try:integration_device(db,principal,robot.property_id,robot.id,p['device_id'],'mapping_telemetry')
        except HTTPException:continue
        m=db.get(AdminMapVersion,p['map_version_id'])
        if not m or m.status=='archived':continue
        qualified.append((row,m))
    if not qualified:return empty
    qualified.sort(key=lambda item:item[0].payload['captured_at'],reverse=True)
    latest,m=qualified[0];p=latest.payload
    result={**empty,'source':'physical','property_id':robot.property_id,'floor_id':robot.floor_id,
            'map_id':m.map_id,'map_revision':m.map_revision,'robot_id':robot.id,
            'reason':'Inbound-only mapping telemetry; physical controls remain disabled.'}
    at=datetime.now(timezone.utc)
    pose_proof=None;pose_footprint=None
    for row,version in qualified:
        if version.id!=m.id:continue
        q=row.payload;kind=q['measurement']['kind']
        age=max(0,(at-datetime.fromisoformat(q['captured_at'])).total_seconds());fresh=age<=15
        result[kind]={'schema_version':'1.0','kind':kind,'property_id':m.property_id,'floor_id':m.floor_id,'map_id':m.map_id,'map_revision':m.map_revision,
            'frame_id':'map','source':'physical','captured_at':q['captured_at'],'received_at':q['received_at'],
            'freshness':'fresh' if fresh else 'stale','age_seconds':age,'connected':fresh,
            'physical_dispatch_enabled':False,'allow_live_connection':False,'data':q['measurement']['data']}
        result['freshness']={**result['freshness'],kind:'fresh' if fresh else 'stale'}
        result['capabilities']={**result['capabilities'],'live_'+kind:fresh}
        if kind=='pose':
            result['localization']=q['measurement']['data']['localization'] if fresh else 'unknown'
            if fresh:
                pose_proof=q.get('frame_alignment_proof');pose_footprint=q.get('footprint')
    result['connection']='connected' if any(v=='fresh' for v in result['freshness'].values()) else 'disconnected'
    # An old transform or footprint cannot certify current alignment.
    if pose_proof:
        result['frame_alignment']='verified';result['frame_alignment_proof']=pose_proof
    result['footprint']=pose_footprint
    return result

class SessionGrid(Input):
    schema_version:Literal['2.0']='2.0'
    event_id:str=Field(min_length=1,max_length=100)
    property_id:str=Field(min_length=1,max_length=100)
    robot_id:str=Field(min_length=1,max_length=100)
    device_id:str=Field(min_length=1,max_length=100)
    captured_at:AwareDatetime
    frame_id:Literal['map']='map'
    grid_order:Literal['top_left_row_major']='top_left_row_major'
    data:MapGrid

class SaveSession(Revision):
    name:str|None=Field(default=None,min_length=2,max_length=160)

def session_grid_record(db,s):
    return db.scalar(select(ManagementRecord).where(ManagementRecord.property_id==s.property_id,ManagementRecord.kind=='mapping_session_grid',ManagementRecord.subject_id==s.id))

@router.post('/integrations/mapping/sessions/{id}/grid',status_code=201)
def receive_session_grid(id:str,data:SessionGrid,user=Depends(integrator),db=Depends(get_db)):
    binding=integration_device(db,user,data.property_id,data.robot_id,data.device_id,'mapping_telemetry')
    s=db.get(MappingSession,id)
    if not s or s.property_id!=data.property_id or s.robot_id!=data.robot_id:
        raise HTTPException(422,'Select the explicitly prepared session for this registered robot')
    if s.status!='prepared':raise HTTPException(409,'This mapping preparation has already been saved or discarded')
    if data.robot_id!=db.get(Robot,data.robot_id).id or s.floor_id!=db.get(Robot,data.robot_id).floor_id:
        raise HTTPException(422,'The registered robot floor changed; prepare a matching session')
    payload=data.model_dump(mode='json');payload['captured_at']=data.captured_at.astimezone(timezone.utc).isoformat()
    digest=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    row=session_grid_record(db,s)
    if row and row.payload['event_id']==data.event_id:
        if row.payload['fingerprint']!=digest:raise HTTPException(409,'Grid event identifier reused with different data')
        return {'schema_version':'2.0','created':False,'received_at':row.updated_at,'physical_execution_enabled':False}
    age=(datetime.now(timezone.utc)-data.captured_at).total_seconds()
    if not -5<=age<=60:raise HTTPException(422,'Grid capture timestamp must be recent and verified')
    if row and row.payload['captured_at']>=payload['captured_at']:raise HTTPException(409,'An older grid cannot replace the latest session measurement')
    received=now();payload.update(fingerprint=digest,received_at=received,binding_id=binding.id)
    if row:row.payload=payload;row.updated_at=received
    else:db.add(ManagementRecord(property_id=s.property_id,kind='mapping_session_grid',subject_id=s.id,payload=payload,updated_at=received))
    db.flush();return {'schema_version':'2.0','created':True,'received_at':received,'physical_execution_enabled':False}

@router.get('/admin/mapping/sessions/{id}/grid')
def view_session_grid(id:str,user=Depends(admin),db=Depends(get_db)):
    s=record(db,MappingSession,id,user);row=session_grid_record(db,s)
    missing={'schema_version':'2.0','session_id':s.id,'available':False,'data':None,'captured_at':None,'received_at':None,'freshness':'unknown','physical_execution_enabled':False,
             'reason':'No qualified occupancy grid has been received for this preparation.'}
    if not row:return missing
    from .models import User
    from .integration_access_v2 import IntegrationDeviceBindingV2
    b=db.get(IntegrationDeviceBindingV2,row.payload['binding_id'])
    try:integration_device(db,db.get(User,b.integration_user_id) if b else None,s.property_id,s.robot_id,row.payload['device_id'],'mapping_telemetry')
    except HTTPException:return {**missing,'reason':'Publisher authority is unavailable or expired; stored data is not live.'}
    age=max(0,(datetime.now(timezone.utc)-datetime.fromisoformat(row.payload['captured_at'])).total_seconds())
    return {**missing,'available':True,'data':row.payload['data'],'source':'physical','robot_id':s.robot_id,
            'captured_at':row.payload['captured_at'],'received_at':row.payload['received_at'],'age_seconds':age,
            'freshness':'fresh' if age<=15 else 'stale','reason':'Received occupancy grid; this is not a commissioning or localization approval.'}

@router.post('/admin/mapping/sessions/{id}/save',status_code=201)
def save_session_grid(id:str,data:SaveSession,user=Depends(admin),db=Depends(get_db)):
    s=record(db,MappingSession,id,user);exact_revision(s,data.revision)
    if s.status!='prepared':raise HTTPException(409,'This preparation is already saved or discarded; saved maps are never overwritten')
    view=view_session_grid(id,user,db)
    if not view['available']:raise HTTPException(409,'A qualified received occupancy grid is required before saving')
    floor=record(db,Floor,s.floor_id,user)
    if s.robot_id and record(db,Robot,s.robot_id,user).floor_id!=floor.id:raise HTTPException(409,'Robot floor changed; prepare a matching session')
    name=data.name.strip() if data.name is not None else named_session_view(db,s)['name']
    if len(name)<2:raise HTTPException(422,'Enter a map name')
    grid=dict(view['data']);grid.update(base_map_id=floor.map_id,base_map_revision=floor.map_revision,
        source_robot_id=s.robot_id,source_session_id=s.id,source_captured_at=view['captured_at'],source_received_at=view['received_at'])
    # Render the received trinary grid directly; row 0 is explicitly top-left.
    # No raw LaserScan conversion or invented occupancy/pose is possible here.
    import io
    from PIL import Image
    from .db import RUNTIME
    image=io.BytesIO();Image.frombytes('L',(grid['width'],grid['height']),bytes({0:255,100:0,-1:127}[c] for c in grid['cells'])).save(image,format='PNG')
    folder=RUNTIME/'maps';folder.mkdir(exist_ok=True);filename=uid('admin-map-')+'.png';(folder/filename).write_bytes(image.getvalue())
    m=AdminMapVersion(property_id=s.property_id,floor_id=s.floor_id,map_id=floor.map_id,map_revision=uid('rev-'),name=name,
        description='Occupancy grid received from the registered mapping publisher.',geometry=grid,points=[],image_filename=filename,created_by=user.id)
    db.add(m);db.flush();store_map(m)
    s.map_version_id=m.id;s.status='saved';s.updated_at=now();s.revision+=1;db.flush()
    audit(db,s.property_id,user.id,'admin.mapping.received_grid_saved',m.id,{'session_id':s.id,'robot_id':s.robot_id,'captured_at':view['captured_at'],'hardware_command_sent':False})
    from .admin_api import map_view
    return {'schema_version':'2.0','session':named_session_view(db,s),'map':map_view(m),'physical_execution_enabled':False}
