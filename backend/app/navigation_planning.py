"""Versioned planning only. No robot transport, invented route or execution clock.

Patrol recurrence delegates to the existing bounded WorkflowSchedule engine.
Plans pin immutable map versions; configured initial pose is never telemetry.
"""
import hashlib,json,math
from datetime import datetime,timezone
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException
from pydantic import Field,StrictBool,model_validator
from sqlalchemy import select,update
from .db import get_db,now,uid
from .models import ManagementRecord,Floor,Robot,Checkpoint,Mission,MissionEvent
from .admin_models import AdminMapVersion
from .resident_access import Input
from .security import current_user,scope,record
from .services import audit,dump
from .scheduling import Recurrence,ScheduleInput,create as create_schedule
from .control_api import assert_no_manual_control

router=APIRouter(prefix='/api/v2/navigation',tags=['Navigation preparation'])

def operator(user=Depends(current_user)):
    if user.role not in ['admin','manager']:raise HTTPException(403,'Administrator or property manager permission required')
    return user

def active_map(db,id,user):
    m=record(db,AdminMapVersion,id,user);f=db.get(Floor,m.floor_id)
    if m.status!='published' or not f or f.map_id!=m.map_id or f.map_revision!=m.map_revision:raise HTTPException(409,'Select the current published immutable map version')
    return m

def annotations(m):
    from .mapping_v2 import annotation_view
    return annotation_view(m)

def mapped_points(db,m):
    return [a for a in annotations(m) if a.get('checkpoint_id') and (cp:=db.get(Checkpoint,a['checkpoint_id'])) and cp.active and cp.access_scope=='shared' and cp.floor_id==m.floor_id and cp.x is not None and cp.y is not None]

def validate_robot(db,id,m,user):
    r=record(db,Robot,id,user)
    if r.property_id!=m.property_id or r.floor_id!=m.floor_id:raise HTTPException(422,'Assign equipment on this map floor')
    return r

def map_view(db,m):
    return {'id':m.id,'name':m.name,'property_id':m.property_id,'floor_id':m.floor_id,'map_id':m.map_id,'map_revision':m.map_revision,'annotations':mapped_points(db,m),'restrictions_navigation_enforced':False}

@router.get('/maps')
def maps(property_id:str,user=Depends(operator),db=Depends(get_db)):
    scope(db,user,property_id);rows=[]
    for m in db.scalars(select(AdminMapVersion).where(AdminMapVersion.property_id==property_id,AdminMapVersion.status=='published')):
        f=db.get(Floor,m.floor_id)
        if f and f.map_id==m.map_id and f.map_revision==m.map_revision:rows.append(map_view(db,m))
    return {'schema_version':'2.0','maps':rows,'physical_dispatch_enabled':False}

class NavigationPoseProposal(Input):
    x:float=Field(allow_inf_nan=False)
    y:float=Field(allow_inf_nan=False)
    yaw:float=Field(ge=-math.pi,le=math.pi,allow_inf_nan=False)

class NavigationPlanInput(Input):
    property_id:str
    name:str=Field(min_length=2,max_length=160)
    robot_id:str
    map_version_id:str
    destination_id:str
    final_yaw:float=Field(ge=-math.pi,le=math.pi,allow_inf_nan=False)
    initial_pose:NavigationPoseProposal|None=None
    idempotency_key:str=Field(min_length=8,max_length=80,pattern=r'^[A-Za-z0-9_-]+$')

def view(row):return {'schema_version':'2.0','id':row.subject_id,**row.payload,'created_at':row.created_at,'updated_at':row.updated_at,'physical_dispatch_enabled':False,'route_preview':{'status':'unavailable','reason':'No verified hardware planner route has been received for this request.','points':[]},'localization_status':'unverified','initial_pose_applied':False}

def plan_row(db,id,user):
    row=db.scalar(select(ManagementRecord).where(ManagementRecord.kind=='navigation_plan',ManagementRecord.subject_id==id))
    if not row:raise HTTPException(404,'Plan not found')
    scope(db,user,row.property_id);return row

@router.get('/plans')
def plans(property_id:str,user=Depends(operator),db=Depends(get_db)):
    scope(db,user,property_id)
    return [view(r) for r in db.scalars(select(ManagementRecord).where(ManagementRecord.property_id==property_id,ManagementRecord.kind=='navigation_plan').order_by(ManagementRecord.created_at.desc()))]

@router.post('/plans',status_code=201)
def prepare(data:NavigationPlanInput,user=Depends(operator),db=Depends(get_db)):
    scope(db,user,data.property_id)
    if data.initial_pose and user.role!='admin':raise HTTPException(403,'Only administrators may prepare initial pose configuration')
    key='NP-'+hashlib.sha256((user.id+':'+data.idempotency_key).encode()).hexdigest()[:32]
    payload=data.model_dump(mode='json',exclude={'idempotency_key'})
    old=db.scalar(select(ManagementRecord).where(ManagementRecord.property_id==data.property_id,ManagementRecord.kind=='navigation_plan',ManagementRecord.subject_id==key))
    if old:
        if old.payload['request']!=payload:raise HTTPException(409,'Request key already used for different plan')
        return view(old)
    m=active_map(db,data.map_version_id,user)
    if m.property_id!=data.property_id:raise HTTPException(422,'Property does not match map')
    validate_robot(db,data.robot_id,m,user)
    destination=next((a for a in mapped_points(db,m) if a['id']==data.destination_id),None)
    if not destination:raise HTTPException(422,'Select a named waypoint on this immutable map version')
    if data.initial_pose:
        g=m.geometry; ox,oy,heading=g['origin']; dx=data.initial_pose.x-ox;dy=data.initial_pose.y-oy
        col=math.floor((math.cos(heading)*dx+math.sin(heading)*dy)/g['resolution']); bottom=math.floor((-math.sin(heading)*dx+math.cos(heading)*dy)/g['resolution']); row_index=g['height']-1-bottom
        if not 0<=col<g['width'] or not 0<=row_index<g['height'] or g['cells'][row_index*g['width']+col]!=0:raise HTTPException(422,'Initial pose proposal must be on a known free cell of this map')
    # These are configuration values only: no publish or localization command exists.
    row=ManagementRecord(id=uid('MR-'),property_id=m.property_id,kind='navigation_plan',subject_id=key,payload={'request':payload,'name':data.name,'robot_id':data.robot_id,'map_version_id':m.id,'map_id':m.map_id,'map_revision':m.map_revision,'destination':destination,'final_yaw':data.final_yaw,'initial_pose_proposal':data.initial_pose.model_dump() if data.initial_pose else None,'status':'prepared','revision':1,'created_by':user.id,'mission_id':None})
    db.add(row);audit(db,m.property_id,user.id,'navigation.plan_prepared',key,{'map_version_id':m.id,'execution_authorised':False});db.flush();return view(row)

class NavigationPlanAction(Input):
    revision:int=Field(ge=1,strict=True)
    action:Literal['pause','resume','cancel','request_mission','start']
    reason:str=Field(min_length=3,max_length=2000)

@router.post('/plans/{id}/control')
def control(id:str,data:NavigationPlanAction,user=Depends(operator),db=Depends(get_db)):
    row=plan_row(db,id,user)
    claimed=db.execute(update(ManagementRecord).where(ManagementRecord.id==row.id,ManagementRecord.payload['revision'].as_integer()==data.revision).values(updated_at=now()))
    if claimed.rowcount!=1:raise HTTPException(409,'Plan changed. Refresh before continuing')
    db.refresh(row);p=dict(row.payload)
    if data.action=='start':raise HTTPException(409,'Physical dispatch disabled; commissioning and a verified planner are required')
    if p['status']=='cancelled':raise HTTPException(409,'Plan is cancelled')
    if p.get('mission_id'):raise HTTPException(409,'A mission request already exists; manage that request separately')
    if data.action=='pause':
        if p['status']!='prepared':raise HTTPException(409,'Only prepared planning requests can be paused')
        p['status']='paused'
    elif data.action=='resume':
        if p['status']!='paused':raise HTTPException(409,'Plan is not paused')
        active_map(db,p['map_version_id'],user);p['status']='prepared'
    elif data.action=='cancel':p['status']='cancelled'
    elif data.action=='request_mission':
        if p['status']!='prepared':raise HTTPException(409,'Resume the plan before requesting a mission')
        m=active_map(db,p['map_version_id'],user);r=validate_robot(db,p['robot_id'],m,user)
        assert_no_manual_control(r.id)
        # Acquire the robot row before checking conflicts (SQLite write reservation).
        db.execute(update(Robot).where(Robot.id==r.id).values(name=r.name))
        if db.scalar(select(Mission.id).where(Mission.robot_id==r.id,Mission.status.in_(['PENDING_APPROVAL','QUEUED','RUNNING','PAUSED']))):raise HTTPException(409,'Equipment already has an outstanding mission; resolve it first')
        mission=Mission(id='MS-'+id,property_id=row.property_id,robot_id=r.id,type='inspection',status='PENDING_APPROVAL',checkpoint_ids=[p['destination']['checkpoint_id']],map_id=m.map_id,map_revision=m.map_revision,source='physical',route=[])
        db.add(mission);db.flush();db.add(MissionEvent(property_id=row.property_id,mission_id=mission.id,kind='navigation_request',message='Named-waypoint request prepared. No route, pose application or physical dispatch was performed.'))
        p['mission_id']=mission.id;p['status']='requested'
    p['revision']+=1;p['reason']=data.reason;row.payload=p;row.updated_at=now();audit(db,row.property_id,user.id,'navigation.plan_'+data.action,id,{'reason':data.reason,'physical_dispatch_enabled':False});db.flush();return view(row)

class NavigationPatrolStop(Input):
    annotation_id:str
    dwell_seconds:int=Field(default=10,ge=0,le=3600,strict=True)

class NavigationPatrolInput(Input):
    property_id:str
    name:str=Field(min_length=2,max_length=160)
    robot_id:str
    map_version_id:str
    stops:list[NavigationPatrolStop]=Field(min_length=1,max_length=29)
    return_to_parking:StrictBool=False
    parking_id:str|None=None
    recurrence:Recurrence
    waiting_timeout_minutes:int=Field(default=60,ge=5,le=1440,strict=True)
    idempotency_key:str=Field(min_length=8,max_length=80,pattern=r'^[A-Za-z0-9_-]+$')
    @model_validator(mode='after')
    def validate_stops(self):
        if len({s.annotation_id for s in self.stops})!=len(self.stops):raise ValueError('Choose each patrol point once; use recurrence to repeat the route')
        if self.return_to_parking and not self.parking_id:raise ValueError('Choose a saved parking location')
        return self

def patrol_view(db,row):
    from .scheduling import schedule_view
    return {**schedule_view(db,row),'schema_version':'2.0','patrol':row.template.get('patrol'),'pose_at_observation_policy':'verified_capture_time_pose_or_location_unverified','physical_dispatch_enabled':False}

@router.get('/patrols')
def patrols(property_id:str,user=Depends(operator),db=Depends(get_db)):
    from .scheduling import WorkflowSchedule
    scope(db,user,property_id)
    return [patrol_view(db,s) for s in db.scalars(select(WorkflowSchedule).where(WorkflowSchedule.property_id==property_id).order_by(WorkflowSchedule.created_at.desc())) if s.template.get('patrol')]

@router.post('/patrols',status_code=201)
def create_patrol(data:NavigationPatrolInput,user=Depends(operator),db=Depends(get_db)):
    from .scheduling import WorkflowSchedule
    scope(db,user,data.property_id);m=active_map(db,data.map_version_id,user)
    if m.property_id!=data.property_id:raise HTTPException(422,'Property does not match map')
    r=validate_robot(db,data.robot_id,m,user);db.execute(update(Robot).where(Robot.id==r.id).values(name=r.name))
    assert_no_manual_control(r.id)
    point_by_id={a['id']:a for a in mapped_points(db,m)};points=[]
    for stop in data.stops:
        a=point_by_id.get(stop.annotation_id)
        if not a or a['kind']!='inspection':raise HTTPException(422,'NavigationPatrolInput stops must be inspection points on this version')
        points.append(a)
    if data.return_to_parking:
        parking=point_by_id.get(data.parking_id)
        if not parking or parking['kind']!='parking':raise HTTPException(422,'Return location must be a parking annotation on this version')
        points.append(parking)
    payload=data.model_dump(mode='json',exclude={'idempotency_key'})
    # A separate namespace protects older clients' idempotency keys.
    key='navpatrol_'+hashlib.sha256(data.idempotency_key.encode()).hexdigest()[:40]
    schedule_id='SCH-'+hashlib.sha256((user.id+':'+key).encode()).hexdigest()[:32]
    existing=db.get(WorkflowSchedule,schedule_id)
    if existing:
        if existing.template.get('patrol',{}).get('request')!=payload:raise HTTPException(409,'NavigationPatrolInput request key already used for different configuration')
        return patrol_view(db,existing)
    if db.scalar(select(Mission.id).where(Mission.robot_id==r.id,Mission.status.in_(['QUEUED','RUNNING','PAUSED']))):raise HTTPException(409,'Equipment is occupied by an outstanding mission')
    schedule=ScheduleInput(property_id=data.property_id,name=data.name,kind='inspection',robot_id=r.id,floor_id=m.floor_id,checkpoint_ids=[a['checkpoint_id'] for a in points],recurrence=data.recurrence,waiting_timeout_minutes=data.waiting_timeout_minutes,idempotency_key=key)
    result=create_schedule(schedule,user,db);row=db.get(WorkflowSchedule,result['id'])
    row.template={**row.template,'patrol':{'request':payload,'map_version_id':m.id,'ordered_stops':[{'annotation_id':s.annotation_id,'checkpoint_id':a['checkpoint_id'],'name':a['name'],'x':a['x'],'y':a['y'],'yaw':a['yaw'],'dwell_seconds':s.dwell_seconds} for s,a in zip(data.stops,points)],'return_parking':points[-1] if data.return_to_parking else None,'execution_authorised':False}}
    audit(db,m.property_id,user.id,'navigation.patrol_prepared',row.id,{'map_version_id':m.id,'physical_dispatch_enabled':False});db.flush();return patrol_view(db,row)

class NavigationPatrolControl(Input):
    revision:int=Field(ge=1,strict=True)
    action:Literal['pause','resume','skip_next','cancel_future']
    reason:str=Field(min_length=3,max_length=2000)

@router.post('/patrols/{id}/control')
def patrol_control(id:str,data:NavigationPatrolControl,user=Depends(operator),db=Depends(get_db)):
    from .scheduling import WorkflowSchedule,Control,control as schedule_control
    row=record(db,WorkflowSchedule,id,user)
    if not row.template.get('patrol'):raise HTTPException(404,'NavigationPatrolInput not found')
    schedule_control(id,Control(**data.model_dump()),user,db)
    return patrol_view(db,row)
