"""Bounded, property-local workflow request scheduling. This module has no transport.

The timer creates review requests only; no approval or execution call is made here.
Occurrences are preallocated with stable unique keys so restart cannot duplicate work.
"""
import asyncio, logging
from datetime import datetime, timezone, timedelta, time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import AwareDatetime, Field, model_validator,ValidationError,StrictInt
from sqlalchemy import String, Integer, ForeignKey, JSON, UniqueConstraint, select, update
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base, SessionLocal, get_db, now, uid
from .models import Scoped, Property, Floor, Checkpoint, Robot, Capability, Mission, MissionEvent, SupportRequest, ManagementRecord
from .resident_access import Input
from .security import manager, scope, record
from .services import audit, dump
from .delivery import TransportationDetails

class WorkflowSchedule(Scoped, Base):
    __tablename__='workflow_schedules'
    name:Mapped[str]=mapped_column(String(160))
    kind:Mapped[str]=mapped_column(String(40))
    timezone:Mapped[str]=mapped_column(String(80))
    status:Mapped[str]=mapped_column(String(30),default='active')
    robot_id:Mapped[str|None]=mapped_column(ForeignKey('robots.id'),nullable=True)
    floor_id:Mapped[str]=mapped_column(ForeignKey('floors.id'))
    map_id:Mapped[str]=mapped_column(String(100))
    map_revision:Mapped[str]=mapped_column(String(40))
    rules:Mapped[dict]=mapped_column(JSON,default=dict)
    template:Mapped[dict]=mapped_column(JSON,default=dict)
    created_by:Mapped[str]=mapped_column(ForeignKey('users.id'))
    reason:Mapped[str]=mapped_column(String(2000),default='')
    revision:Mapped[int]=mapped_column(Integer,default=1)
    __mapper_args__={'version_id_col':revision}

class WorkflowOccurrence(Scoped, Base):
    __tablename__='workflow_occurrences'
    schedule_id:Mapped[str]=mapped_column(ForeignKey('workflow_schedules.id'),index=True)
    ordinal:Mapped[int]=mapped_column(Integer)
    planned_at:Mapped[str]=mapped_column(String(40))
    status:Mapped[str]=mapped_column(String(30),default='waiting')
    mission_id:Mapped[str|None]=mapped_column(ForeignKey('missions.id'),nullable=True,unique=True)
    delivery_ids:Mapped[list]=mapped_column(JSON,default=list)
    reason:Mapped[str]=mapped_column(String(2000),default='')
    __table_args__=(UniqueConstraint('schedule_id','ordinal'),)

class Recurrence(Input):
    mode:Literal['once','repeat','daily','weekly','weekdays','interval']='once'
    start_at:AwareDatetime
    end_at:AwareDatetime|None=None
    count:int=Field(default=1,ge=1,le=100,strict=True)
    interval_minutes:int=Field(default=60,ge=5,le=525600,strict=True)
    weekdays:list[StrictInt]=Field(default_factory=list,max_length=7)
    working_start:str=Field(default='00:00',pattern=r'^([01]\d|2[0-3]):[0-5]\d$')
    working_end:str=Field(default='23:59',pattern=r'^([01]\d|2[0-3]):[0-5]\d$')
    @model_validator(mode='after')
    def valid(self):
        if not 2000<=self.start_at.year<=2100 or (self.end_at and not 2000<=self.end_at.year<=2100):raise ValueError('Scheduling dates must be between years 2000 and 2100')
        if self.working_start>=self.working_end:raise ValueError('Working hours must end after they start on the same day')
        if len(set(self.weekdays))!=len(self.weekdays) or any(isinstance(d,bool) or d not in range(7) for d in self.weekdays):raise ValueError('Weekdays are unique integers Monday 0 through Sunday 6')
        if self.mode in ['weekly','weekdays'] and not self.weekdays:raise ValueError('Choose at least one weekday')
        if self.mode=='once' and self.count!=1:raise ValueError('A single run has exactly one occurrence')
        if self.end_at and (self.end_at<self.start_at or self.end_at-self.start_at>timedelta(days=732)):raise ValueError('End date must follow start within two years')
        return self

def property_timezone(prop):
    name=(prop.settings or {}).get('time_zone',(prop.settings or {}).get('timezone','Asia/Kolkata'))
    try:return name,ZoneInfo(name)
    except (ZoneInfoNotFoundError,TypeError):raise HTTPException(422,'Configure a valid IANA property timezone before scheduling')

def upcoming(rule,zone):
    """Wall-clock daily/weekly rules retain the property's time across DST.
    Nonexistent wall times are skipped; ambiguous times use the first fold once.
    """
    start=rule.start_at.astimezone(zone); result=[]; limit=rule.end_at.astimezone(timezone.utc) if rule.end_at else rule.start_at.astimezone(timezone.utc)+timedelta(days=732)
    for i in range(210000):
        if rule.mode in ['repeat','interval']:
            candidate=(rule.start_at.astimezone(timezone.utc)+timedelta(minutes=rule.interval_minutes*i)).astimezone(zone)
        else:
            candidate=(start.replace(tzinfo=None)+timedelta(days=i)).replace(tzinfo=zone,fold=0)
            if candidate.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None)!=candidate.replace(tzinfo=None):continue
        utc=candidate.astimezone(timezone.utc)
        if utc>limit:break
        if rule.mode=='once' and i:break
        if rule.mode=='weekly' and candidate.weekday() not in rule.weekdays:continue
        if rule.mode=='weekdays' and candidate.weekday() not in rule.weekdays:continue
        if not rule.working_start<=candidate.strftime('%H:%M')<=rule.working_end:continue
        result.append(utc.isoformat())
        if len(result)>=rule.count:break
    if not result:raise HTTPException(422,'No occurrences fit the dates and working hours')
    return result

class ScheduleInput(Input):
    property_id:str
    name:str=Field(min_length=2,max_length=160)
    kind:Literal['inspection','cleaning','material_delivery']
    robot_id:str|None=None
    floor_id:str
    checkpoint_ids:list[str]=Field(min_length=1,max_length=30)
    priority:Literal['low','normal','high','urgent']='normal'
    recurrence:Recurrence
    waiting_timeout_minutes:int=Field(default=60,ge=5,le=1440,strict=True)
    failure_action:Literal['pause_schedule']='pause_schedule'
    completion_action:Literal['wait_for_next','pause_schedule']='wait_for_next'
    material:TransportationDetails|None=None
    idempotency_key:str=Field(min_length=8,max_length=80,pattern=r'^[A-Za-z0-9_-]+$')

router=APIRouter(prefix='/api/v1/manager/workflow-schedules',tags=['Workflow schedules'])

def ordered(db,s):return list(db.scalars(select(WorkflowOccurrence).where(WorkflowOccurrence.schedule_id==s.id).order_by(WorkflowOccurrence.ordinal)))

def schedule_view(db,s):
    rows=ordered(db,s)
    return {**dump(s),'approval_policy':'manager_review_required','physical_dispatch_enabled':False,'occurrences':[dump(o) for o in rows],'upcoming':[{'id':o.id,'ordinal':o.ordinal,'at':o.planned_at,'local_at':datetime.fromisoformat(o.planned_at).astimezone(ZoneInfo(s.timezone)).isoformat(),'status':o.status} for o in rows if o.status=='waiting'][:10]}

def validate_template(db,pid,floor_id,cp_ids,robot_id,kind):
    f=db.get(Floor,floor_id)
    if not f or f.property_id!=pid:raise HTTPException(422,'Choose a floor in this property')
    canonical=db.scalar(select(ManagementRecord).where(ManagementRecord.property_id==pid,ManagementRecord.kind=='map',ManagementRecord.subject_id==f.id))
    if not f.map_id or not canonical or canonical.payload.get('map_id')!=f.map_id or canonical.payload.get('map_revision')!=f.map_revision:raise HTTPException(422,'Publish or import a matching current floor occupancy map first')
    if len(set(cp_ids))!=len(cp_ids):raise HTTPException(422,'Select each workflow stop once; repeat the workflow using recurrence')
    for cid in cp_ids:
        cp=db.get(Checkpoint,cid)
        if not cp or cp.property_id!=pid or cp.floor_id!=floor_id or not cp.active or cp.access_scope!='shared' or cp.x is None or cp.y is None:raise HTTPException(422,'Use active mapped shared checkpoints on the selected floor')
    if robot_id:
        r=db.get(Robot,robot_id)
        if not r or r.property_id!=pid or r.floor_id!=floor_id:raise HTTPException(422,'Choose registered equipment on this floor')
        capability='material_delivery' if kind=='material_delivery' else kind
        if not db.scalar(select(Capability.id).where(Capability.robot_id==r.id,Capability.name==capability,Capability.enabled==True)):
            raise HTTPException(422,'Selected equipment does not support this workflow capability')
    else:raise HTTPException(422,'Assign capable equipment to this workflow')
    return f

def material_template(db,data,user):
    material=None
    if data.kind=='material_delivery':
        from .delivery import TransportationInput,validate_transportation
        if not data.material:raise HTTPException(422,'Configure material transportation details')
        try:material=TransportationInput.model_validate({**data.material.model_dump(),'property_id':data.property_id,'name':data.name,'priority':data.priority})
        except ValidationError:raise HTTPException(422,'Enter valid material transportation details, quantities and authorised people')
        validate_transportation(db,material,user)
        if material.robot_id!=data.robot_id:raise HTTPException(422,'Workflow and transportation robot must match')
        if [material.pickup_checkpoint_id,*material.destination_checkpoint_ids]!=data.checkpoint_ids:raise HTTPException(422,'Material stops must match the ordered workflow checkpoints')
    elif data.material is not None:raise HTTPException(422,'Materials belong only to a material transportation schedule')
    return material

@router.post('/preview')
def preview(data:ScheduleInput,user=Depends(manager),db=Depends(get_db)):
    scope(db,user,data.property_id);name,zone=property_timezone(db.get(Property,data.property_id))
    validate_template(db,data.property_id,data.floor_id,data.checkpoint_ids,data.robot_id,data.kind);material_template(db,data,user)
    dates=upcoming(data.recurrence,zone)
    return {'timezone':name,'occurrences':[{'at':d,'local_at':datetime.fromisoformat(d).astimezone(zone).isoformat()} for d in dates],'count':len(dates),'approval_policy':'manager_review_required','physical_dispatch_enabled':False}

@router.get('')
def schedules(property_id:str,user=Depends(manager),db=Depends(get_db)):
    scope(db,user,property_id)
    return [schedule_view(db,s) for s in db.scalars(select(WorkflowSchedule).where(WorkflowSchedule.property_id==property_id).order_by(WorkflowSchedule.created_at.desc()))]

@router.post('',status_code=201)
def create(data:ScheduleInput,user=Depends(manager),db=Depends(get_db)):
    import hashlib,json
    scope(db,user,data.property_id)
    key='SCH-'+hashlib.sha256((user.id+':'+data.idempotency_key).encode()).hexdigest()[:32]
    payload=data.model_dump(mode='json',exclude={'idempotency_key'})
    old=db.get(WorkflowSchedule,key)
    if old:
        if old.template.get('request')!=payload:raise HTTPException(409,'Schedule key reused with different configuration')
        return schedule_view(db,old)
    if data.recurrence.start_at<datetime.now(timezone.utc)-timedelta(minutes=5):raise HTTPException(422,'Choose a current or future start time; historical runs cannot be replayed')
    f=validate_template(db,data.property_id,data.floor_id,data.checkpoint_ids,data.robot_id,data.kind)
    tz,zone=property_timezone(db.get(Property,data.property_id));dates=upcoming(data.recurrence,zone)
    if data.robot_id:
        window=timedelta(minutes=data.waiting_timeout_minutes)
        for existing in db.scalars(select(WorkflowSchedule).where(WorkflowSchedule.robot_id==data.robot_id,WorkflowSchedule.status.in_(['active','paused','cancelling']))):
            existing_window=timedelta(minutes=existing.template['waiting_timeout_minutes'])
            if any(datetime.fromisoformat(d)<datetime.fromisoformat(o.planned_at)+existing_window and datetime.fromisoformat(o.planned_at)<datetime.fromisoformat(d)+window for o in ordered(db,existing) if o.status not in ['cancelled','skipped','completed'] for d in dates):raise HTTPException(409,'Robot reservation overlaps an existing workflow schedule')
        if any(datetime.fromisoformat(b)-datetime.fromisoformat(a)<window for a,b in zip(dates,dates[1:])):raise HTTPException(422,'Occurrence interval must allow the configured waiting timeout')
    material=material_template(db,data,user)
    s=WorkflowSchedule(id=key,property_id=data.property_id,name=data.name,kind=data.kind,timezone=tz,status='active',robot_id=data.robot_id,floor_id=f.id,map_id=f.map_id,map_revision=f.map_revision,rules=data.recurrence.model_dump(mode='json'),template={'request':payload,'checkpoint_ids':data.checkpoint_ids,'priority':data.priority,'waiting_timeout_minutes':data.waiting_timeout_minutes,'completion_action':data.completion_action},created_by=user.id)
    db.add(s);db.flush()
    for index,date in enumerate(dates,1):
        o=WorkflowOccurrence(id=key+'-'+str(index),property_id=s.property_id,schedule_id=s.id,ordinal=index,planned_at=date,status='waiting',delivery_ids=[]);db.add(o);db.flush()
        if material:
            from .delivery import create_transportation_trips
            trips=create_transportation_trips(db,material,user,s.id,index,date)
            o.delivery_ids=[d.id for d in trips]
    audit(db,s.property_id,user.id,'schedule.created',s.id,{'count':len(dates),'kind':s.kind,'timezone':tz,'approval_policy':'manager_review_required'});db.flush()
    return schedule_view(db,s)

def block_reason(db,s):
    f=db.get(Floor,s.floor_id)
    if not f or f.map_id!=s.map_id or f.map_revision!=s.map_revision:return 'The active map changed. Create a new validated schedule for its revision.'
    try:validate_template(db,s.property_id,s.floor_id,s.template['checkpoint_ids'],s.robot_id,s.kind)
    except HTTPException as error:return str(error.detail)
    states=['QUEUED','RUNNING']
    if s.template.get('patrol'):
        from .control_api import assert_no_manual_control
        try:assert_no_manual_control(s.robot_id)
        except HTTPException as error:return str(error.detail)
        states+=['PENDING_APPROVAL','PAUSED']
    if s.robot_id and db.scalar(select(Mission.id).where(Mission.robot_id==s.robot_id,Mission.status.in_(states))):return 'Equipment already has an outstanding mission'
    return None

def refresh_outcomes(db,s,clock=None):
    from .delivery import Delivery,emit
    clock=clock or datetime.now(timezone.utc)
    rows=ordered(db,s)
    for o in rows:
        if o.status not in ['requested','waiting']:continue
        if o.delivery_ids:
            trips=[db.get(Delivery,i) for i in o.delivery_ids]
            for d in trips:
                if o.status=='requested' and d.status in ['AWAITING_LOADING','AWAITING_RECEIPT'] and clock-datetime.fromisoformat(d.updated_at)>timedelta(minutes=s.template['waiting_timeout_minutes']):
                    emit(db,d,'ON_HOLD',s.created_by,'waiting_timeout','Confirmation waiting timeout expired; authorised review required')
            if any(d.status in ['FAILED','RETURN_REQUIRED','REJECTED','ON_HOLD','CANCELLED'] for d in trips):
                s.status='paused';s.reason='A material trip requires review. Future trips remain blocked.';o.status='failed';o.reason=s.reason
            elif all(d.status=='DELIVERED' and d.receipt for d in trips):o.status='completed'
        elif o.mission_id:
            m=db.get(Mission,o.mission_id)
            if m.status=='COMPLETED':o.status='completed'
            elif m.status in ['FAILED','CANCELLED']:
                o.status='failed';s.status='paused';s.reason='An occurrence failed or was cancelled; review before resuming.'
        if o.status=='completed' and s.template.get('completion_action')=='pause_schedule':s.status='paused';s.reason='Completion action requests manager review'
    if rows and all(o.status in ['completed','skipped','cancelled'] for o in rows):s.status='cancelled' if s.rules.get('future_cancelled') else 'completed'

def tick_due_schedules(db,clock=None,property_id=None):
    """Internal clock injection is test-only, never a request parameter.
    At most one due occurrence per schedule is released; overdue backlog is skipped.
    """
    clock=clock or datetime.now(timezone.utc);released=[]
    query=select(WorkflowSchedule).where(WorkflowSchedule.status.in_(['active','paused','cancelling']))
    if property_id:query=query.where(WorkflowSchedule.property_id==property_id)
    for s in db.scalars(query):
        refresh_outcomes(db,s,clock)
        if s.status!='active':continue
        rows=ordered(db,s);past=[o for o in rows if o.status=='waiting' and datetime.fromisoformat(o.planned_at)<=clock]
        if not past:continue
        # A restart must not emit a burst of missed runs. Older occurrences are explicit skips.
        for o in past[:-1]:
            if o.delivery_ids:
                from .delivery import cancel_unstarted_trips
                cancel_unstarted_trips(db,o.delivery_ids,s.created_by,'Missed occurrence skipped after service delay')
            o.status='skipped';o.reason='Missed occurrence skipped after service delay'
        o=past[-1]
        prior=[p for p in rows if p.ordinal<o.ordinal and p.status not in ['completed','skipped','cancelled']]
        if prior:continue
        if clock-datetime.fromisoformat(o.planned_at)>timedelta(minutes=s.template['waiting_timeout_minutes']):
            o.status='skipped';o.reason='Start window expired';
            if o.delivery_ids:
                from .delivery import cancel_unstarted_trips
                cancel_unstarted_trips(db,o.delivery_ids,s.created_by,o.reason)
            continue
        reason=block_reason(db,s)
        if reason:s.status='paused';s.reason=reason;continue
        # Atomic claim plus unique ordinal prevent duplicate requests across timer workers.
        claim=db.execute(update(WorkflowOccurrence).where(WorkflowOccurrence.id==o.id,WorkflowOccurrence.status=='waiting').values(status='requested'))
        if claim.rowcount!=1:continue
        o.status='requested'
        if not o.delivery_ids:
            m=Mission(id='MS-'+o.id,property_id=s.property_id,robot_id=s.robot_id,type=s.kind,status='PENDING_APPROVAL',priority=s.template['priority'],checkpoint_ids=s.template['checkpoint_ids'],map_id=s.map_id,map_revision=s.map_revision,source='physical',route=[])
            db.add(m);db.flush();o.mission_id=m.id;db.add(MissionEvent(property_id=s.property_id,mission_id=m.id,kind='scheduled_request',message='Scheduled workflow request awaits authorised review; physical dispatch is disabled.'))
        audit(db,s.property_id,s.created_by,'schedule.occurrence_requested',o.id,{'mission_id':o.mission_id,'delivery_ids':o.delivery_ids});released.append(o.id)
    db.flush();return released

class Control(Input):
    revision:int=Field(ge=1,strict=True)
    action:Literal['pause','resume','skip_next','cancel_future']
    reason:str=Field(min_length=3,max_length=2000)

@router.post('/{id}/control')
def control(id:str,data:Control,user=Depends(manager),db=Depends(get_db)):
    s=record(db,WorkflowSchedule,id,user)
    if s.revision!=data.revision:raise HTTPException(409,'Schedule changed. Refresh before continuing')
    refresh_outcomes(db,s)
    if s.status in ['cancelled','completed']:raise HTTPException(409,'This schedule has no future occurrences to change')
    if data.action=='pause':s.status='paused'
    elif data.action=='resume':
        reason=block_reason(db,s)
        if reason:raise HTTPException(409,reason)
        failed=[o for o in ordered(db,s) if o.status=='failed']
        if failed:raise HTTPException(409,'Failed occurrences cannot be repeated automatically. Resolve or create a new reviewed schedule.')
        s.status='active'
    elif data.action in ['skip_next','cancel_future']:
        rows=[o for o in ordered(db,s) if o.status=='waiting']
        if data.action=='skip_next':rows=rows[:1]
        from .delivery import cancel_unstarted_trips
        for o in rows:
            cancel_unstarted_trips(db,o.delivery_ids,user.id,data.reason);o.status='skipped' if data.action=='skip_next' else 'cancelled';o.reason=data.reason
        if data.action=='cancel_future':
            s.rules={**s.rules,'future_cancelled':True}
            s.status='cancelling' if any(o.status=='requested' for o in ordered(db,s)) else 'cancelled'
    s.reason=data.reason;audit(db,s.property_id,user.id,'schedule.'+data.action,s.id,{'reason':data.reason});db.flush();return schedule_view(db,s)

@router.post('/process-due')
def process_due(property_id:str,user=Depends(manager),db=Depends(get_db)):
    scope(db,user,property_id);ids=tick_due_schedules(db,property_id=property_id)
    return {'requested_occurrence_ids':ids,'physical_dispatch_enabled':False}

async def run_workflow_scheduler():
    while True:
        try:
            with SessionLocal() as db:tick_due_schedules(db);db.commit()
        except Exception:logging.getLogger(__name__).exception('Workflow request scheduling failed; no transport command was sent')
        await asyncio.sleep(30)
