"""Administrator manual-control API; production adapter is permanently disconnected.

Only explicitly opted-in, labelled isolated inventory can use the memory adapter.
No URL, topic, socket, device, address, transport injection or physical output exists.
"""
import os
import hashlib
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from .db import get_db, SessionLocal, uid, now, RUNTIME
from .models import Robot, User, ManagementRecord, Mission, Session
from .security import admin, record, scope, properties, request_token, token_hash
from .services import audit
from .control import ControlRuntime, ControlError

router=APIRouter(prefix='/api/v1/admin/control',tags=['Isolated operator control'])
PHYSICAL={'physical_command_output_enabled':False,'physical_dispatch_enabled':False,'allow_live_connection':False}
from .control_contracts import ControlGrant as GrantInput, IsolatedCommissioning as CommissionInput, ControlCommand as CommandInput, ControlStop as StopInput

def fixture_enabled():
    # The primary production workspace can never opt in, even through the flag.
    return os.environ.get('REINSPECT_CONTROL_ISOLATED')=='1' and os.environ.get('REINSPECT_WORKSPACE')!='production'
def grant_subject(robot_id,operator_id):
    return 'operator-'+hashlib.sha256((robot_id+'\0'+operator_id).encode()).hexdigest()

def entry(db,robot,kind,subject):
    return db.scalar(select(ManagementRecord).where(ManagementRecord.property_id==robot.property_id,ManagementRecord.kind==kind,ManagementRecord.subject_id==subject))
def timestamp(value):
    try:
        d=datetime.fromisoformat(value.replace('Z','+00:00'))
        return d if d.tzinfo else None
    except (ValueError,TypeError,AttributeError):return None

def eligibility(db,robot,user):
    if not fixture_enabled() or robot.source!='isolated_control_fixture':return 'Physical adapter unavailable; this robot cannot receive control commands'
    grant=entry(db,robot,'control_grant',grant_subject(robot.id,user.id))
    until=timestamp((grant.payload if grant else {}).get('expires_at'))
    if not grant or not grant.payload.get('enabled') or not until or until<=datetime.now(timezone.utc):return 'An explicit, unexpired operator grant is required'
    commissioning=entry(db,robot,'control_fixture_commission',robot.id)
    if not commissioning or commissioning.payload.get('status')!='isolated_fixture_validated':return 'Valid isolated fixture commissioning evidence is required'
    if db.scalar(select(Mission.id).where(Mission.robot_id==robot.id,Mission.status.in_(['QUEUED','RUNNING']))):return 'An autonomous mission is already queued or running'
    return None

def watchdog_authorization(robot_id,owner_id,auth_session_id):
    with SessionLocal() as db:
        user=db.get(User,owner_id);robot=db.get(Robot,robot_id)
        auth=db.get(Session,auth_session_id) if auth_session_id else None
        if not auth or auth.user_id!=owner_id or auth.expires_at<=now():return 'authentication_session_expired_or_revoked'
        if not user or not user.active or user.role!='admin' or not robot or robot.property_id not in properties(db,user):return 'operator_authorization_revoked'
        return eligibility(db,robot,user)
from .control_lock import IsolatedProcessGuard
process_guard=IsolatedProcessGuard(RUNTIME/'control-memory-adapter.lock')
runtime=ControlRuntime(threaded=True,authorization=watchdog_authorization,on_close=process_guard.close)

def safe_call(fn,*args,**kwargs):
    try:return fn(*args,**kwargs)
    except ControlError as exc:raise HTTPException(exc.status,exc.detail) from exc

def assert_no_manual_control(robot_id):
    """Call before autonomous execution authorization; never creates a connection."""
    runtime.tick()
    if runtime.owner(robot_id):raise HTTPException(409,'Release the exclusive manual control session before autonomous operation')

def available(db,robot,user):
    reason=eligibility(db,robot,user)
    if reason:raise HTTPException(409,reason)

@router.get('/robots')
def robots(user=Depends(admin),db=Depends(get_db)):
    rows=[]
    for robot in db.scalars(select(Robot).where(Robot.property_id.in_(properties(db,user)))):
        reason=eligibility(db,robot,user)
        grant=entry(db,robot,'control_grant',grant_subject(robot.id,user.id))
        rows.append({'id':robot.id,'name':robot.name,'property_id':robot.property_id,'floor_id':robot.floor_id,
          'operational_mode':'isolated_manual' if not reason else 'unavailable','connection_status':'isolated_adapter' if not reason else 'disconnected',
          'control_available':not bool(reason),'restriction':reason,'operator_grant':grant.payload if grant else None,
          'physical_emergency_stop':'unknown','communication_health':'isolated_controller_only' if not reason else 'unavailable',
          'camera':None,'scan':None,'pose':None,'occupancy_grid':None,
          'capabilities':{'camera':False,'scan':False,'pose':False,'physical_motion':False,'isolated_manual_control':not bool(reason)},
          'session':runtime.status(robot.id,user.id),**PHYSICAL})
    return {'robots':rows,'isolated_fixture_configuration_allowed':fixture_enabled(),**PHYSICAL}

@router.put('/robots/{robot_id}/grants/{operator_id}')
def grant(robot_id:str,operator_id:str,data:GrantInput,user=Depends(admin),db=Depends(get_db)):
    robot=record(db,Robot,robot_id,user);operator=db.get(User,operator_id)
    if not operator or not operator.active or operator.role!='admin' or robot.property_id not in properties(db,operator):raise HTTPException(422,'Choose an active administrator assigned to this property')
    if not data.expires_at.tzinfo:raise HTTPException(422,'Use a timezone-aware grant expiry')
    if data.enabled and not datetime.now(timezone.utc)<data.expires_at<=datetime.now(timezone.utc)+timedelta(hours=8):raise HTTPException(422,'Grant must expire within eight hours')
    item=entry(db,robot,'control_grant',grant_subject(robot.id,operator_id))
    if not item:item=ManagementRecord(property_id=robot.property_id,kind='control_grant',subject_id=grant_subject(robot.id,operator_id));db.add(item)
    item.payload={'operator_id':operator_id,'robot_id':robot.id,'enabled':data.enabled,'expires_at':data.expires_at.isoformat(),'granted_by':user.id};item.updated_at=now()
    if not data.enabled:
        lease=runtime.owner(robot.id)
        if lease and lease.owner_id==operator_id:runtime.stop(lease.id,operator_id,'operator_grant_revoked',True)
    audit(db,robot.property_id,user.id,'control.operator_grant.updated',robot.id,item.payload);return {**item.payload,**PHYSICAL}

@router.post('/robots/{robot_id}/fixture-commissioning')
def commission(robot_id:str,data:CommissionInput,user=Depends(admin),db=Depends(get_db)):
    robot=record(db,Robot,robot_id,user)
    if not fixture_enabled() or robot.source!='isolated_control_fixture':raise HTTPException(403,'Commissioning of physical equipment is not supported by this application')
    item=entry(db,robot,'control_fixture_commission',robot.id)
    if not item:item=ManagementRecord(property_id=robot.property_id,kind='control_fixture_commission',subject_id=robot.id);db.add(item)
    item.payload={**data.model_dump(),'status':'isolated_fixture_validated','validated_by':user.id,'validated_at':now(),'physical_commissioning_status':'unknown'}
    audit(db,robot.property_id,user.id,'control.fixture.validated',robot.id,item.payload);return {**item.payload,**PHYSICAL}

@router.post('/robots/{robot_id}/sessions',status_code=201)
def acquire(robot_id:str,request:Request,user=Depends(admin),db=Depends(get_db)):
    robot=record(db,Robot,robot_id,user);available(db,robot,user)
    auth=db.scalar(select(Session).where(Session.token_hash==token_hash(request_token(request))))
    if not auth:raise HTTPException(401,'Sign in required')
    safe_call(process_guard.acquire)
    result=safe_call(runtime.acquire,robot.id,user.id,uid('control-'),auth.id)
    audit(db,robot.property_id,user.id,'control.session.acquired',robot.id,{'session_id':result['id'],**PHYSICAL});return result

def owned(db,user,session_id):
    lease=runtime.leases.get(session_id)
    if not lease or lease.owner_id!=user.id:raise HTTPException(404,'Control session not found')
    robot=record(db,Robot,lease.robot_id,user);return lease,robot

@router.post('/sessions/{session_id}/command')
def command(session_id:str,data:CommandInput,user=Depends(admin),db=Depends(get_db)):
    lease,robot=owned(db,user,session_id)
    reason=eligibility(db,robot,user)
    if reason:
        runtime.stop(lease.id,user.id,'authorization_or_commissioning_lost',True);raise HTTPException(409,reason)
    return safe_call(runtime.command,session_id,user.id,data.sequence,data.sent_at_ms,data.hold_enabled,data.linear_mps,data.angular_rps,data.hold_generation)

@router.post('/sessions/{session_id}/stop')
def stop(session_id:str,data:StopInput,user=Depends(admin),db=Depends(get_db)):
    lease,robot=owned(db,user,session_id)
    result=safe_call(runtime.stop,session_id,user.id,data.reason,data.release)
    audit(db,robot.property_id,user.id,'control.session.stopped',robot.id,{'reason':data.reason,'released':data.release,**PHYSICAL});return result
