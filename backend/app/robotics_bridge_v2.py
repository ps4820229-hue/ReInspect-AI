"""Bounded authenticated relay for the supplied loopback non-motion robotics API.

No Jetson socket, nonce, ROS, camera, motor or navigation transport lives here.
An existing scoped publisher relays actual API envelopes and correlated receipts.
"""
import hashlib
import json
import math
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.routing import APIRoute
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator, field_validator
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from .db import get_db, now, uid
from .integration_access_v2 import integration_device
from .models import ManagementRecord, Robot, User, Session
from .security import admin, integrator, record, properties, request_token, token_hash
from .services import audit

class BoundedBridgeRoute(APIRoute):
    def get_route_handler(self):
        handler=super().get_route_handler()
        async def bounded(request):
            if request.method=='POST':
                try:length=int(request.headers.get('content-length','0'))
                except ValueError:raise HTTPException(400,'Invalid body size')
                if length<0 or length>14*1024*1024:raise HTTPException(413,'Bridge request exceeds bounds')
                receive=request._receive;total=0
                async def limited():
                    nonlocal total
                    message=await receive();total+=len(message.get('body',b''))
                    if total>14*1024*1024:raise HTTPException(413,'Bridge request exceeds bounds')
                    return message
                request._receive=limited
            return await handler(request)
        return bounded
router=APIRouter(prefix='/api/v2',tags=['Authenticated non-motion robotics relay'],route_class=BoundedBridgeRoute)
SNAPSHOT='robotics_bridge_snapshot_v2'
COMMAND='robotics_bridge_request_v2'
FRESH_SECONDS=5
PENDING_SECONDS=15
RESULT_SECONDS=120
OPERATIONS=Literal['start','stop','resume','save','load','reload-check','recover-check']
FORBIDDEN={'nonce','action_nonce','authorization','bearer','token','password','private_key','x-reinspect-action'}

def utc():return datetime.now(timezone.utc)
def timestamp(value):
    try:
        stamp=datetime.fromisoformat(value.replace('Z','+00:00'))
        if stamp.tzinfo is None:raise ValueError()
        return stamp
    except (AttributeError,TypeError,ValueError):raise ValueError('Timezone-aware source timestamp required')

def bounded_json(value,limit):
    def check(v,depth=0):
        if depth>20:raise ValueError('Nested payload exceeds bounds')
        if isinstance(v,dict):
            if len(v)>200:raise ValueError('Object exceeds bounds')
            for k,item in v.items():
                if len(k)>200 or 'nonce' in k.lower() or k.lower().replace('-','_') in {x.replace('-','_') for x in FORBIDDEN}:raise ValueError('Secrets and action nonces are prohibited')
                check(item,depth+1)
        elif isinstance(v,list):
            if len(v)>1_000_000:raise ValueError('Array exceeds bounds')
            for item in v:check(item,depth+1)
        elif isinstance(v,float) and not math.isfinite(v):raise ValueError('Finite JSON values required')
        elif isinstance(v,str) and len(v)>16000:raise ValueError('String exceeds bounds')
    check(value)
    if len(json.dumps(value,allow_nan=False,separators=(',',':')).encode())>limit:raise ValueError('Payload exceeds size bounds')

class Input(BaseModel):model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
class Identity(Input):
    schema_version:Literal['2.0']='2.0'
    property_id:str=Field(min_length=1,max_length=100)
    robot_id:str=Field(min_length=1,max_length=100)
    device_id:str=Field(min_length=1,max_length=100)

class SnapshotData(Input):
    mapping:dict
    controller:dict|None=None
    maps:dict|None=None
    navigation:dict|None=None
    @model_validator(mode='after')
    def source_schema(self):
        value=self.model_dump();bounded_json(value,12*1024*1024)
        envelope=self.mapping
        if set(envelope)!={'server_time','snapshot','age_s','fresh'}:raise ValueError('Supply the actual mapping snapshot API envelope')
        timestamp(envelope['server_time'])
        if type(envelope['fresh']) is not bool:raise ValueError('Explicit mapping freshness required')
        age=envelope['age_s']
        if age is not None and (type(age) not in (int,float) or not math.isfinite(age) or age<0):raise ValueError('Invalid mapping age')
        if self.navigation and (self.navigation.get('physical_execution_enabled') is not False or self.navigation.get('autonomous_motion_enabled') is not False):raise ValueError('Physical navigation remains blocked')
        source=envelope['snapshot']
        if source is None:return self
        if not isinstance(source,dict) or source.get('schema_version')!='live-manual-map-1' or source.get('source')!='GENUINE_LIVE_ROS0_MANUAL_MAPPING' or source.get('simulated') is not False:raise ValueError('Actual supported robotics snapshot schema required')
        timestamp(source.get('generated_at'))
        grid=source.get('map')
        if grid is not None:
            if not isinstance(grid,dict):raise ValueError('Map object required')
            w,h=grid.get('width'),grid.get('height');cells=grid.get('data');res=grid.get('resolution');origin=grid.get('origin')
            if type(w) is not int or type(h) is not int or not 0<w<=4096 or not 0<h<=4096 or w*h>1_000_000:raise ValueError('Map dimensions exceed bounds')
            if not isinstance(cells,list) or len(cells)!=w*h or any(type(v) is not int or not -1<=v<=100 for v in cells):raise ValueError('Raw ROS occupancy values must be -1 through 100')
            if type(res) not in (int,float) or not 0<res<=10:raise ValueError('Positive map resolution required')
            if not isinstance(origin,dict) or set(origin)!={'x','y','yaw'} or any(type(v) not in (int,float) or not math.isfinite(v) for v in origin.values()):raise ValueError('Finite original map origin required')
            if grid.get('grid_order','bottom_left_row_major')!='bottom_left_row_major':raise ValueError('Raw ROS bottom-up row order required')
            if not isinstance(grid.get('frame_id'),str) or len(grid['frame_id'])>100 or type(grid.get('stamp')) not in (float,int):raise ValueError('Original map frame and capture stamp required')
        pose=source.get('pose')
        if pose is not None:
            if not isinstance(pose,dict) or any(type(pose.get(k)) not in (int,float) for k in ('x','y','yaw','stamp')):raise ValueError('Finite capture-time pose required')
        scan=source.get('scan')
        if scan is not None:
            if not isinstance(scan,dict) or not isinstance(scan.get('points_map'),list) or len(scan['points_map'])>20000:raise ValueError('Bounded scan overlay required')
            if any(not isinstance(p,list) or len(p)!=2 or any(type(v) not in (int,float) for v in p) for p in scan['points_map']):raise ValueError('Finite XY overlay points required')
            if not isinstance(scan.get('ranges'),list) or len(scan['ranges'])>20000:raise ValueError('Bounded original scan ranges required')
        trajectory=source.get('trajectory',[])
        if not isinstance(trajectory,list) or len(trajectory)>2000:raise ValueError('Bounded source trajectory required')
        return self

class SnapshotInput(Identity):
    event_id:str=Field(min_length=1,max_length=100)
    captured_at:AwareDatetime
    sequence:int=Field(ge=0,strict=True)
    data:SnapshotData
    @model_validator(mode='after')
    def clocks(self):
        if not -5<=(utc()-self.captured_at).total_seconds()<=30:raise ValueError('Relay capture timestamp is stale or future dated')
        return self

def snapshot_row(db,robot_id):return db.scalar(select(ManagementRecord).where(ManagementRecord.kind==SNAPSHOT,ManagementRecord.subject_id==robot_id))
def bound_row(db,robot,user):
    row=snapshot_row(db,robot.id)
    if not row:return None
    p=row.payload
    principal=db.get(User,p['integration_user_id'])
    integration_device(db,principal,robot.property_id,robot.id,p['device_id'],'mapping_telemetry')
    if p['floor_id']!=robot.floor_id:raise HTTPException(409,'Robot floor binding changed; await a matching fresh bridge snapshot')
    return row
def is_fresh(row):
    if not row:return False
    p=row.payload;envelope=p['data']['mapping'];source=envelope.get('snapshot')
    if not source or not envelope['fresh'] or envelope['age_s'] is None or envelope['age_s']>3:return False
    return all(-2<=(utc()-timestamp(stamp)).total_seconds()<=FRESH_SECONDS for stamp in [p['captured_at'],p['received_at'],envelope['server_time'],source['generated_at']])

def transport_fresh(row):
    """A current authenticated helper may report an old stopped/paused graph.

    Non-motion lifecycle requests use transport freshness. Sensor rendering keeps
    its independent original capture-time guards; no old grid becomes live.
    """
    if not row:return False
    p=row.payload;envelope=p['data']['mapping']
    # The helper's fresh/age_s describe the graph file, not HTTP reachability.
    # A paused graph can be old while a non-motion stop/save request is valid.
    if not envelope.get('snapshot'):return False
    return all(-2<=(utc()-timestamp(stamp)).total_seconds()<=FRESH_SECONDS for stamp in [p['captured_at'],p['received_at'],envelope['server_time']])

@router.post('/integrations/robotics-bridge/snapshot',status_code=201)
def receive(data:SnapshotInput,user=Depends(integrator),db=Depends(get_db)):
    binding=integration_device(db,user,data.property_id,data.robot_id,data.device_id,'mapping_telemetry')
    robot=db.get(Robot,data.robot_id);row=snapshot_row(db,robot.id)
    payload=data.model_dump(mode='json');digest=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    if row:
        old=row.payload
        if data.event_id==old['event_id']:
            if old['digest']!=digest:raise HTTPException(409,'Event identity reused with a different snapshot')
            return {'created':False,'snapshot_seq':old['sequence'],'physical_dispatch_enabled':False}
        if data.sequence<=old['sequence']:raise HTTPException(409,'Snapshot sequence must strictly increase')
    payload.update(floor_id=robot.floor_id,integration_user_id=user.id,binding_id=binding.id,digest=digest,received_at=now())
    if row:
        old=row.payload
        changed=db.execute(update(ManagementRecord).where(ManagementRecord.id==row.id,ManagementRecord.payload==old).values(payload=payload,updated_at=now()).execution_options(synchronize_session=False))
        if changed.rowcount!=1:raise HTTPException(409,'Snapshot advanced concurrently; retry with a fresh sequence')
    else:
        row=ManagementRecord(id='BRIDGE-'+hashlib.sha256(robot.id.encode()).hexdigest()[:32],property_id=robot.property_id,kind=SNAPSHOT,subject_id=robot.id,payload=payload);db.add(row)
        try:db.flush()
        except IntegrityError:raise HTTPException(409,'Snapshot initialized concurrently; retry with a fresh sequence')
    return {'created':True,'snapshot_seq':data.sequence,'physical_dispatch_enabled':False}

@router.get('/admin/robotics-bridge/{robot_id}/snapshot')
def read_snapshot(robot_id:str,user=Depends(admin),db=Depends(get_db)):
    robot=record(db,Robot,robot_id,user);row=bound_row(db,robot,user);p=row.payload if row else {};fresh=is_fresh(row)
    return {'schema_version':'2.0','property_id':robot.property_id,'floor_id':robot.floor_id,'robot_id':robot.id,'device_id':p.get('device_id'),'available':bool(row),'freshness':'fresh' if fresh else 'stale' if row else 'unavailable','transport_fresh':transport_fresh(row),'captured_at':p.get('captured_at'),'received_at':p.get('received_at'),'snapshot_seq':p.get('sequence'),'data':p.get('data'),'grid_order':'bottom_left_row_major','physical_dispatch_enabled':False,'autonomous_motion_enabled':False}

class Operation(Input):
    operation:OPERATIONS
    confirm_operation:Literal[True]
    map_name:str|None=Field(default=None,pattern=r'^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$')
    create_version:bool|None=Field(default=None,strict=True)
    @field_validator('confirm_operation',mode='before')
    @classmethod
    def explicit_confirmation(cls,value):
        if value is not True:raise ValueError('Explicit boolean confirmation required')
        return value
    @model_validator(mode='after')
    def fields(self):
        if self.operation in ('start','stop','resume'):
            if self.map_name is not None or self.create_version is not None:raise ValueError('Start, stop and resume have empty remote bodies')
        elif not self.map_name:raise ValueError('Safe explicit map_name required')
        if self.create_version is not None and self.operation!='save':raise ValueError('create_version only applies to save')
        return self

def command_view(row):return {'id':row.id,'request_id':row.id,'state':row.payload['status'],**{k:v for k,v in row.payload.items() if k not in ('auth_session_id','integration_user_id','binding_id')},'physical_dispatch_enabled':False}
def commands(db,robot_id):return list(db.scalars(select(ManagementRecord).where(ManagementRecord.kind==COMMAND,ManagementRecord.payload['robot_id'].as_string()==robot_id).order_by(ManagementRecord.created_at.desc(),ManagementRecord.id)))
def expired_commands(db,rows):
    for row in rows:
        p=row.payload
        if p['status'] in ('PENDING','DELIVERED','QUEUED') and timestamp(p['expires_at'])<=utc():
            row.payload={**p,'status':'UNKNOWN','completed_at':now(),'reason':'Request expired; outcome not known. Never retry automatically.'};row.updated_at=now()
    # Retain a bounded 100 command records; audit history remains separate.
    for row in rows[100:]:
        if row.payload['status'] in ('SUCCEEDED','FAILED','UNKNOWN') and not db.scalar(select(ManagementRecord.id).where(ManagementRecord.kind=='mapping_artifact_transfer_v2',ManagementRecord.subject_id==row.id)):db.delete(row)

@router.post('/admin/robotics-bridge/{robot_id}/requests',status_code=201)
def create_request(robot_id:str,data:Operation,request:Request,user=Depends(admin),db=Depends(get_db)):
    robot=record(db,Robot,robot_id,user);bridge=bound_row(db,robot,user)
    if not transport_fresh(bridge):raise HTTPException(409,'Waiting for the authenticated Jetson connection')
    rows=commands(db,robot.id);expired_commands(db,rows)
    if any(r.payload['status'] in ('PENDING','DELIVERED','QUEUED') for r in rows):raise HTTPException(409,'Wait for the existing mapping request outcome; no automatic retry is allowed')
    auth=db.scalar(select(Session).where(Session.token_hash==token_hash(request_token(request))))
    if not auth:raise HTTPException(401,'Sign in required')
    p={**data.model_dump(exclude_none=True),'mapping_session_id':bridge.payload['data']['mapping']['snapshot'].get('mapping',{}).get('session_id'),'property_id':robot.property_id,'floor_id':robot.floor_id,'robot_id':robot.id,'device_id':bridge.payload['device_id'],'binding_id':bridge.payload['binding_id'],'integration_user_id':bridge.payload['integration_user_id'],'requested_by':user.id,'auth_session_id':auth.id,'status':'PENDING','created_at':now(),'expires_at':(utc()+timedelta(seconds=PENDING_SECONDS)).isoformat(),'remote_request_id':None,'receipt':None}
    request_id=uid('RBREQ-')
    row=ManagementRecord(id=request_id,property_id=robot.property_id,kind=COMMAND,subject_id=request_id,payload=p);db.add(row);db.flush()
    audit(db,robot.property_id,user.id,'robotics_bridge.requested',row.id,{'operation':data.operation,'map_name':data.map_name,'physical_dispatch_enabled':False})
    return command_view(row)

@router.get('/admin/robotics-bridge/{robot_id}/requests')
def read_requests(robot_id:str,user=Depends(admin),db=Depends(get_db)):
    robot=record(db,Robot,robot_id,user);rows=commands(db,robot.id);expired_commands(db,rows)
    return {'requests':[command_view(r) for r in rows[:100]],'physical_dispatch_enabled':False}

@router.get('/admin/robotics-bridge/{robot_id}/requests/{request_id}')
def read_request(robot_id:str,request_id:str,user=Depends(admin),db=Depends(get_db)):
    robot=record(db,Robot,robot_id,user);row=record(db,ManagementRecord,request_id,user)
    if row.kind!=COMMAND or row.payload['robot_id']!=robot.id:raise HTTPException(404,'Bridge request not found')
    expired_commands(db,[row]);return command_view(row)

@router.post('/integrations/robotics-bridge/poll')
def poll(data:Identity,user=Depends(integrator),db=Depends(get_db)):
    integration_device(db,user,data.property_id,data.robot_id,data.device_id,'mapping_telemetry')
    robot=db.get(Robot,data.robot_id);rows=commands(db,robot.id);expired_commands(db,rows);out=[]
    for row in reversed(rows):
        p=row.payload
        if p['status']!='PENDING' or p['device_id']!=data.device_id or p['integration_user_id']!=user.id:continue
        owner=db.get(User,p['requested_by']);session=db.get(Session,p['auth_session_id'])
        if not owner or not owner.active or owner.role!='admin' or robot.property_id not in properties(db,owner) or not session or session.user_id!=owner.id or session.expires_at<=now() or p['floor_id']!=robot.floor_id:
            row.payload={**p,'status':'UNKNOWN','reason':'Request authority expired or was revoked; not dispatched'};continue
        if not transport_fresh(bound_row(db,robot,owner)):continue
        after={**p,'status':'DELIVERED','delivered_at':now(),'expires_at':(utc()+timedelta(seconds=RESULT_SECONDS)).isoformat()}
        changed=db.execute(update(ManagementRecord).where(ManagementRecord.id==row.id,ManagementRecord.payload==p).values(payload=after,updated_at=now()).execution_options(synchronize_session=False))
        if changed.rowcount==1:out.append({'id':row.id,**{k:after[k] for k in ('operation','map_name','create_version','mapping_session_id','expires_at') if k in after}})
    return {'requests':out,'physical_dispatch_enabled':False}

class Result(Identity):
    status:Literal['QUEUED','SUCCEEDED','FAILED','UNKNOWN']
    remote_request_id:str|None=Field(default=None,pattern=r'^[a-f0-9]{32}$')
    receipt:dict
    @model_validator(mode='after')
    def actual_receipt(self):
        bounded_json(self.receipt,65536)
        if self.status in ('QUEUED','SUCCEEDED') and not self.remote_request_id:raise ValueError('Correlated remote request identity required')
        if self.remote_request_id and self.receipt.get('request_id')!=self.remote_request_id:raise ValueError('Remote receipt identity mismatch')
        if self.status=='SUCCEEDED' and (self.receipt.get('state')!='SUCCEEDED' or self.receipt.get('ok') is not True):raise ValueError('Actual successful completion receipt required')
        if self.status=='QUEUED' and self.receipt.get('state')!='QUEUED':raise ValueError('Actual queued receipt required')
        return self

@router.post('/integrations/robotics-bridge/requests/{request_id}/result')
def result(request_id:str,data:Result,user=Depends(integrator),db=Depends(get_db)):
    integration_device(db,user,data.property_id,data.robot_id,data.device_id,'mapping_telemetry')
    row=record(db,ManagementRecord,request_id,user)
    if row.kind!=COMMAND or row.payload['robot_id']!=data.robot_id:raise HTTPException(404,'Bridge request not found')
    p=row.payload
    if p['device_id']!=data.device_id or p['integration_user_id']!=user.id:raise HTTPException(403,'Bridge request publisher mismatch')
    if data.receipt.get('operation',p['operation'])!=p['operation']:raise HTTPException(409,'Receipt operation differs from immutable request')
    if p['remote_request_id'] and p['remote_request_id']!=data.remote_request_id:raise HTTPException(409,'Remote request identity cannot change')
    if p['status'] in ('SUCCEEDED','FAILED','UNKNOWN'):
        if p['status']==data.status and p['receipt']==data.receipt:return command_view(row)
        raise HTTPException(409,'Request is terminal; no retry or replacement receipt allowed')
    if p['status'] not in ('DELIVERED','QUEUED'):raise HTTPException(409,'Request has not been delivered')
    # A late actual receipt can resolve a still-pending request, but never revive
    # one already marked UNKNOWN by a server cleanup/read. No operation is retried.
    after={**p,'status':data.status,'remote_request_id':data.remote_request_id,'receipt':data.receipt,'result_received_at':now()}
    if data.status!='QUEUED':after['completed_at']=now()
    changed=db.execute(update(ManagementRecord).where(ManagementRecord.id==row.id,ManagementRecord.payload==p).values(payload=after,updated_at=now()).execution_options(synchronize_session=False))
    if changed.rowcount!=1:raise HTTPException(409,'Request result changed concurrently')
    db.refresh(row);audit(db,row.property_id,user.id,'robotics_bridge.result',row.id,{'operation':p['operation'],'status':data.status,'remote_request_id':data.remote_request_id})
    return command_view(row)
