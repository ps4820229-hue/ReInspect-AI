"""Authenticated on-demand WebRTC signaling; never opens a camera or sends robot commands.

Records persist bounded viewing authorization across process restarts. Media flows
directly from the privacy-filtered Jetson track to an authorized video-only peer.
SDP is a short-lived mailbox, never an audit detail or unauthenticated URL.
"""
import asyncio
import hashlib
import json
import io
import os
from pathlib import Path
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File, Form
from fastapi.responses import Response
from PIL import Image, UnidentifiedImageError
from sqlalchemy import select,update
from .db import get_db, SessionLocal, now, uid, RUNTIME
from .models import ManagementRecord, Robot, User, Session, Floor, Zone
from .security import current_user, admin, integrator, record, properties, request_token, token_hash
from .services import audit
from .camera_contracts import CameraPolicy, CameraGrant, CameraPublisherHeartbeat, CameraSDP, CameraEvidenceRequest, CameraEvidenceReceipt, CameraFrame

router=APIRouter(prefix='/api/v1/camera',tags=['On-demand live camera'])
VIEWER_TTL=45
ABSOLUTE_TTL=600
PUBLISHER_TTL=15
FRAME_TTL=3
TARGET={'width':640,'height':480,'fps':15}

def at():return datetime.now(timezone.utc)
def date(value):
    try:
        result=datetime.fromisoformat(value.replace('Z','+00:00')) if isinstance(value,str) else value
        return result if result and result.tzinfo else None
    except (ValueError,TypeError,AttributeError):return None
def fresh(value,seconds):
    value=date(value)
    return bool(value and -2<=(at()-value).total_seconds()<=seconds)
def item(db,robot,kind,subject=None):
    return db.scalar(select(ManagementRecord).where(ManagementRecord.property_id==robot.property_id,ManagementRecord.kind==kind,ManagementRecord.subject_id==(subject or robot.id)))
def save(db,robot,kind,payload,subject=None):
    row=item(db,robot,kind,subject)
    if not row:
        row=ManagementRecord(property_id=robot.property_id,kind=kind,subject_id=subject or robot.id);db.add(row)
    row.payload=payload;row.updated_at=now();db.flush();return row
def grant_id(robot_id,user_id):return hashlib.sha256((robot_id+'\0'+user_id).encode()).hexdigest()
def policy(db,robot):
    row=item(db,robot,'camera_policy')
    return row.payload if row else {'enabled':False,'evidence_enabled':False,'overlay_enabled':False,'revision':0,'privacy_revision':None}
def own_grant(db,robot,user):
    row=item(db,robot,'camera_grant',grant_id(robot.id,user.id))
    return row.payload if row else None
def privacy_scope(db,robot):
    floor=db.get(Floor,robot.floor_id)
    zones=[{'id':z.id,'kind':z.kind,'polygon':z.polygon} for z in db.scalars(select(Zone).where(Zone.property_id==robot.property_id,Zone.floor_id==robot.floor_id,Zone.kind=='restricted').order_by(Zone.id))]
    value={'floor_id':robot.floor_id,'map_revision':floor.map_revision if floor else None,'restricted_zones':zones}
    return {**value,'configuration_digest':hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()}
def viewer(user=Depends(current_user)):
    if user.role not in ['admin','manager']:raise HTTPException(403,'Only authorized administrators and property managers may view live cameras')
    return user
def eligibility(db,robot,user):
    if not user or not user.active or user.role not in ['admin','manager'] or robot.property_id not in properties(db,user):return 'Property authorization revoked'
    p=policy(db,robot)
    if not p.get('enabled'):return 'Live camera viewing is disabled by property policy'
    if p.get('privacy_scope',{}).get('configuration_digest')!=privacy_scope(db,robot)['configuration_digest']:return 'Property map or privacy zones changed; administrator must reconfirm the camera policy'
    grant=own_grant(db,robot,user)
    if not grant or not grant.get('enabled') or not date(grant.get('expires_at')) or date(grant['expires_at'])<=at():return 'An explicit, unexpired live camera grant is required'
    return None
def publisher_online(db,robot):
    p=policy(db,robot);row=item(db,robot,'camera_publisher');v=row.payload if row else {}
    user=db.get(User,p.get('publisher_user_id',''))
    return bool(p.get('enabled') and p.get('privacy_scope',{}).get('configuration_digest')==privacy_scope(db,robot)['configuration_digest'] and user and user.active and user.role=='integration' and robot.property_id in properties(db,user)
        and v.get('publisher_user_id')==user.id and v.get('policy_revision')==p.get('revision') and v.get('privacy_revision')==p.get('privacy_revision')
        and v.get('camera_connected') and v.get('privacy_enforced') and v.get('authorized_inspection') and fresh(v.get('received_at'),PUBLISHER_TTL))
def session_patch(db,row,changes,remove=(),require_active=True):
    """Compare-and-swap the mailbox: a racing heartbeat cannot revive a stop."""
    for _ in range(3):
        before=row.payload
        if require_active and before.get('status')!='active':
            if changes.get('status')=='closed':return False
            raise HTTPException(409,'Viewing session is closed')
        after={**before,**changes}
        for key in remove:after.pop(key,None)
        result=db.execute(update(ManagementRecord).where(ManagementRecord.id==row.id,ManagementRecord.payload==before).values(payload=after,updated_at=now()).execution_options(synchronize_session=False))
        db.expire(row)
        if result.rowcount==1:return True
    raise HTTPException(409,'Viewing session changed. Retry the request')
def close(db,row,reason):
    if row.payload.get('status')!='active':return
    p={**row.payload,'status':'closed','closed_at':now(),'close_reason':reason}
    p.pop('offer_sdp',None);p.pop('answer_sdp',None)
    p.pop('frame',None)
    if not session_patch(db,row,{'status':'closed','closed_at':p['closed_at'],'close_reason':reason},remove=('offer_sdp','answer_sdp','frame','frame_history','metadata_cursor','metadata_publisher_instance_id','metadata_publisher_sequence')):return
    audit(db,row.property_id,p['user_id'],'camera.view.closed',p['robot_id'],{'session_id':row.subject_id,'reason':reason})
def cleanup(db):
    for row in db.scalars(select(ManagementRecord).where(ManagementRecord.kind=='camera_session')):
        v=row.payload
        if v.get('status')!='active':continue
        robot=db.get(Robot,v['robot_id']);user=db.get(User,v['user_id']);auth=db.get(Session,v['auth_session_id'])
        reason=None
        if not fresh(v.get('heartbeat_at'),VIEWER_TTL) or not date(v.get('absolute_expires_at')) or date(v['absolute_expires_at'])<=at():reason='Viewing session expired'
        elif not auth or auth.user_id!=v['user_id'] or not date(auth.expires_at) or date(auth.expires_at)<=at():reason='Authentication session expired or logged out'
        elif not robot:reason='Robot unavailable'
        else:
            reason=eligibility(db,robot,user)
            if not reason and v.get('policy_revision')!=policy(db,robot).get('revision'):reason='Camera policy changed'
            if not reason and not publisher_online(db,robot):reason='Camera offline'
        if reason:close(db,row,reason)
    db.flush()
def sessions(db,robot):
    return [r for r in db.scalars(select(ManagementRecord).where(ManagementRecord.kind=='camera_session',ManagementRecord.property_id==robot.property_id)) if r.payload.get('robot_id')==robot.id and r.payload.get('status')=='active']
def view(row):
    p=row.payload
    return {'id':row.subject_id,'robot_id':p['robot_id'],'status':p['status'],'expires_at':(date(p['heartbeat_at'])+timedelta(seconds=VIEWER_TTL)).isoformat(),'absolute_expires_at':p['absolute_expires_at'],'heartbeat_interval_seconds':15,'ice_servers':[],'reason':p.get('close_reason')}
def owned(db,sid,user):
    cleanup(db)
    row=db.scalar(select(ManagementRecord).where(ManagementRecord.kind=='camera_session',ManagementRecord.subject_id==sid))
    if not row or row.payload.get('user_id')!=user.id:raise HTTPException(404,'Viewing session not found')
    return row
def assert_active(row):
    if row.payload.get('status')!='active':raise HTTPException(409,row.payload.get('close_reason','Viewing session closed'))
def publisher_robot(db,rid,user):
    robot=record(db,Robot,rid,user);p=policy(db,robot)
    if not p.get('enabled') or p.get('publisher_user_id')!=user.id:raise HTTPException(403,'Publisher is not explicitly bound to this robot')
    return robot,p
def publisher_session(db,sid,user):
    cleanup(db)
    row=db.scalar(select(ManagementRecord).where(ManagementRecord.kind=='camera_session',ManagementRecord.subject_id==sid))
    if not row:raise HTTPException(404,'Viewing session not found')
    robot,p=publisher_robot(db,row.payload['robot_id'],user);assert_active(row)
    return row,robot,p
def validate_sdp(sdp,direction):
    lines=[line.strip().lower() for line in sdp.splitlines()]
    if len([s for s in lines if s.startswith('m=video ')])!=1 or any(s.startswith('m=') and not s.startswith('m=video ') for s in lines):raise HTTPException(422,'Exactly one video track and no audio or data channels are allowed')
    if 'a='+direction not in lines or any(s in lines for s in ['a=sendrecv','a='+('sendonly' if direction=='recvonly' else 'recvonly')]):raise HTTPException(422,'Video track direction is invalid')
    if any(s.startswith(('a=ice-ufrag:','a=ice-pwd:')) and len(s)>300 for s in lines):raise HTTPException(422,'Invalid ICE credentials')
    if not any(s.startswith('a=fingerprint:sha-256 ') for s in lines):raise HTTPException(422,'DTLS fingerprint required')

@router.get('/robots/{robot_id}/status')
def status(robot_id:str,user=Depends(viewer),db=Depends(get_db)):
    robot=record(db,Robot,robot_id,user);cleanup(db);p=policy(db,robot);g=own_grant(db,robot,user);online=publisher_online(db,robot)
    pub=item(db,robot,'camera_publisher');reason=eligibility(db,robot,user)
    public_policy=p if user.role=='admin' else {k:p.get(k) for k in ['enabled','evidence_enabled','overlay_enabled','revision','privacy_revision']}
    result={'robot_id':robot.id,'robot_name':robot.name,'connection_status':'online' if online else 'offline','last_connection_at':pub.payload.get('received_at') if pub else None,
        'live_view_available':not reason and online,'reason':reason or (None if online else 'Camera offline — Live viewing unavailable'),'viewer_count':len(sessions(db,robot)),
        'target':TARGET,'capabilities':{'can_manage_access':user.role=='admin','evidence_capture':bool(not reason and p.get('evidence_enabled') and g and g.get('evidence_allowed')),'overlay':bool(p.get('overlay_enabled'))},'policy':public_policy,'own_grant':g}
    if user.role=='admin':
        result['grants']=[r.payload for r in db.scalars(select(ManagementRecord).where(ManagementRecord.kind=='camera_grant',ManagementRecord.property_id==robot.property_id)) if r.payload.get('robot_id')==robot.id]
        result['eligible_users']=[{'id':u.id,'name':u.name,'role':u.role} for u in db.scalars(select(User).where(User.active==True,User.role.in_(['admin','manager','integration']))) if robot.property_id in properties(db,u)]
        result['eligible_viewers']=[u for u in result['eligible_users'] if u['role'] in ['admin','manager']]
        result['eligible_publishers']=[u for u in result['eligible_users'] if u['role']=='integration']
    return result

@router.put('/robots/{robot_id}/policy')
def set_policy(robot_id:str,data:CameraPolicy,user=Depends(admin),db=Depends(get_db)):
    robot=record(db,Robot,robot_id,user);previous=policy(db,robot)
    if data.revision!=previous['revision']:raise HTTPException(409,'Camera policy changed. Refresh and retry')
    pub=db.get(User,data.publisher_user_id)
    if data.enabled and (not pub or not pub.active or pub.role!='integration' or robot.property_id not in properties(db,pub)):raise HTTPException(422,'Choose an active integration account assigned to this property')
    p={**data.model_dump(),'revision':data.revision+1,'privacy_scope':privacy_scope(db,robot),'updated_by':user.id,'updated_at':now()};save(db,robot,'camera_policy',p)
    for row in sessions(db,robot):close(db,row,'Camera policy changed')
    audit(db,robot.property_id,user.id,'camera.policy.updated',robot.id,{'revision':p['revision'],'enabled':p['enabled'],'privacy_revision':p['privacy_revision']});return p

@router.put('/robots/{robot_id}/grants/{operator_id}')
def set_grant(robot_id:str,operator_id:str,data:CameraGrant,user=Depends(admin),db=Depends(get_db)):
    robot=record(db,Robot,robot_id,user);operator=db.get(User,operator_id)
    if not operator or not operator.active or operator.role not in ['admin','manager'] or robot.property_id not in properties(db,operator):raise HTTPException(422,'Choose an active administrator or manager assigned to this property')
    if not data.expires_at.tzinfo or (data.enabled and not at()<data.expires_at<=at()+timedelta(hours=8)):raise HTTPException(422,'Grant must expire within eight hours using a timezone-aware timestamp')
    p={**data.model_dump(mode='json'),'user_id':operator_id,'robot_id':robot.id,'granted_by':user.id};save(db,robot,'camera_grant',p,grant_id(robot.id,operator_id))
    if not data.enabled:
        for row in sessions(db,robot):
            if row.payload['user_id']==operator_id:close(db,row,'Live camera grant revoked')
    if not data.enabled or not data.evidence_allowed:
        for e in db.scalars(select(ManagementRecord).where(ManagementRecord.property_id==robot.property_id,ManagementRecord.kind=='camera_evidence')):
            if e.payload.get('robot_id')==robot.id and e.payload.get('user_id')==operator_id and e.payload.get('status')=='requested':e.payload={**e.payload,'status':'failed','failure_reason':'Evidence permission revoked','storage_status':'not_captured'}
    audit(db,robot.property_id,user.id,'camera.grant.updated',robot.id,p);return p

@router.post('/robots/{robot_id}/sessions',status_code=201)
def start(robot_id:str,request:Request,user=Depends(viewer),db=Depends(get_db)):
    robot=record(db,Robot,robot_id,user);cleanup(db);reason=eligibility(db,robot,user)
    if reason:raise HTTPException(403,reason)
    if not publisher_online(db,robot):raise HTTPException(409,'Camera offline — Live viewing unavailable')
    active=sessions(db,robot)
    if len(active)>=8:raise HTTPException(409,'Camera viewing capacity reached')
    if len([r for r in active if r.payload['user_id']==user.id])>=3:raise HTTPException(409,'Maximum viewing sessions for this account reached')
    auth=db.scalar(select(Session).where(Session.token_hash==token_hash(request_token(request))))
    if not auth:raise HTTPException(401,'Sign in required')
    sid=uid('CAM-');stamp=now();p={'robot_id':robot.id,'user_id':user.id,'auth_session_id':auth.id,'policy_revision':policy(db,robot)['revision'],'status':'active','started_at':stamp,'heartbeat_at':stamp,'absolute_expires_at':(at()+timedelta(seconds=ABSOLUTE_TTL)).isoformat()}
    row=save(db,robot,'camera_session',p,sid);audit(db,robot.property_id,user.id,'camera.view.started',robot.id,{'session_id':sid});return view(row)

@router.post('/sessions/{session_id}/heartbeat')
def heartbeat(session_id:str,user=Depends(viewer),db=Depends(get_db)):
    row=owned(db,session_id,user)
    if row.payload['status']=='active':session_patch(db,row,{'heartbeat_at':now()})
    return view(row)

@router.delete('/sessions/{session_id}')
def stop(session_id:str,user=Depends(viewer),db=Depends(get_db)):
    row=owned(db,session_id,user);close(db,row,'Viewer stopped');return view(row)

@router.post('/sessions/{session_id}/offer')
def offer(session_id:str,data:CameraSDP,user=Depends(viewer),db=Depends(get_db)):
    row=owned(db,session_id,user);assert_active(row);validate_sdp(data.sdp,'recvonly')
    if row.payload.get('offer_sdp'):raise HTTPException(409,'An offer is already pending; start a new session to reconnect')
    session_patch(db,row,{'offer_sdp':data.sdp});return {'status':'pending'}

@router.get('/sessions/{session_id}/answer')
def answer(session_id:str,user=Depends(viewer),db=Depends(get_db)):
    row=owned(db,session_id,user)
    if row.payload['status']!='active':return {'status':'closed','reason':row.payload.get('close_reason')}
    robot=db.get(Robot,row.payload['robot_id']);pub=item(db,robot,'camera_publisher');frame=row.payload.get('frame')
    if not frame and pub and pub.payload.get('frame'):frame={**pub.payload['frame'],'rtp_timestamp':None,'detections':[]}
    # Old telemetry is never presented as a current frame or used for overlays.
    if not frame or not fresh(frame.get('captured_at'),FRAME_TTL):frame=None
    elif not frame.get('clock_synchronized'):frame={**frame,'latency_ms':None}
    if frame and not policy(db,robot).get('overlay_enabled'):frame={**frame,'detections':[]}
    return {'status':'ready' if row.payload.get('answer_sdp') else 'pending','sdp':row.payload.get('answer_sdp'),'frame':frame}

@router.post('/sessions/{session_id}/evidence',status_code=202)
def evidence(session_id:str,data:CameraEvidenceRequest,user=Depends(viewer),db=Depends(get_db)):
    row=owned(db,session_id,user);assert_active(row);robot=db.get(Robot,row.payload['robot_id']);p=policy(db,robot);g=own_grant(db,robot,user)
    if not p.get('evidence_enabled') or not g or not g.get('evidence_allowed'):raise HTTPException(403,'Evidence capture is not authorized')
    if not fresh(data.captured_at,FRAME_TTL):raise HTTPException(422,'Evidence requires a fresh received frame timestamp')
    pub=item(db,robot,'camera_publisher');frame=row.payload.get('frame') or (pub.payload.get('frame') if pub else None)
    matches=[f for f in row.payload.get('frame_history',[]) if date(f.get('captured_at'))==data.captured_at and pub and f.get('publisher_instance_id')==pub.payload.get('publisher_instance_id') and f.get('clock_synchronized') is True]
    if len(matches)>1 or (matches and frame and date(frame.get('captured_at'))==data.captured_at and frame.get('frame_id')!=matches[0]['frame_id']):raise HTTPException(409,'The requested frame identity is ambiguous')
    if matches:frame=matches[0]
    if not frame or date(frame.get('captured_at'))!=data.captured_at or not fresh(frame.get('captured_at'),FRAME_TTL):raise HTTPException(409,'The requested frame is no longer current')
    pending=[r for r in db.scalars(select(ManagementRecord).where(ManagementRecord.kind=='camera_evidence',ManagementRecord.property_id==robot.property_id)) if r.payload.get('session_id')==session_id and r.payload.get('status')=='requested' and fresh(r.payload.get('requested_at'),30)]
    if len(pending)>=3:raise HTTPException(429,'Wait for pending evidence captures')
    recent=[r for r in db.scalars(select(ManagementRecord).where(ManagementRecord.kind=='camera_evidence',ManagementRecord.property_id==robot.property_id)) if r.payload.get('robot_id')==robot.id and r.payload.get('user_id')==user.id and fresh(r.payload.get('requested_at'),60)]
    if len(recent)>=12:raise HTTPException(429,'Evidence capture rate limit reached')
    eid=uid('CAM-EV-');payload={'id':eid,'session_id':session_id,'robot_id':robot.id,'user_id':user.id,'status':'requested','frame_id':frame['frame_id'],'requested_at':now(),'captured_at':data.captured_at.isoformat(),'privacy_revision':p['privacy_revision']};save(db,robot,'camera_evidence',payload,eid)
    audit(db,robot.property_id,user.id,'camera.evidence.requested',robot.id,{'session_id':session_id,'evidence_request_id':eid});return payload

def authorized_evidence(db,eid,user):
    e=db.scalar(select(ManagementRecord).where(ManagementRecord.kind=='camera_evidence',ManagementRecord.subject_id==eid))
    if not e or (e.payload.get('user_id')!=user.id and user.role!='admin'):raise HTTPException(404,'Evidence not found')
    robot=record(db,Robot,e.payload['robot_id'],user);reason=eligibility(db,robot,user);g=own_grant(db,robot,user);p=policy(db,robot)
    if reason or not p.get('evidence_enabled') or not g or not g.get('evidence_allowed'):raise HTTPException(403,'Evidence access is not authorized')
    if e.payload.get('privacy_revision')!=p.get('privacy_revision'):raise HTTPException(403,'Evidence belongs to a previous privacy policy')
    return e,robot

def evidence_public(e):
    return {k:v for k,v in e.payload.items() if k!='storage_file'}|{'image_available':e.payload.get('storage_status')=='stored'}

@router.get('/evidence/{evidence_id}')
def evidence_status(evidence_id:str,user=Depends(viewer),db=Depends(get_db)):
    e,robot=authorized_evidence(db,evidence_id,user);result=evidence_public(e)
    if result['status']=='requested' and not fresh(result['requested_at'],30):result={**result,'status':'failed','failure_reason':'Publisher capture request expired'}
    return result

@router.get('/evidence/{evidence_id}/image')
def evidence_image(evidence_id:str,user=Depends(viewer),db=Depends(get_db)):
    e,robot=authorized_evidence(db,evidence_id,user)
    filename=e.payload.get('storage_file')
    if e.payload.get('storage_status')!='stored' or not filename or Path(filename).name!=filename:raise HTTPException(404,'Evidence image is not available')
    root=(RUNTIME/'camera-evidence').resolve();path=(root/filename).resolve()
    if path.parent!=root or not path.is_file():raise HTTPException(404,'Evidence image is not available')
    audit(db,robot.property_id,user.id,'camera.evidence.viewed',robot.id,{'evidence_request_id':evidence_id})
    return Response(content=path.read_bytes(),media_type='image/jpeg',headers={'Content-Disposition':'attachment; filename="'+evidence_id+'.jpg"','Cache-Control':'no-store'})

@router.get('/robots/{robot_id}/history')
def history(robot_id:str,user=Depends(viewer),db=Depends(get_db)):
    robot=record(db,Robot,robot_id,user);cleanup(db)
    rows=[r for r in db.scalars(select(ManagementRecord).where(ManagementRecord.kind=='camera_session',ManagementRecord.property_id==robot.property_id)) if r.payload.get('robot_id')==robot.id and (user.role=='admin' or r.payload.get('user_id')==user.id)]
    return {'sessions':[{**view(r),'user_id':r.payload['user_id'],'started_at':r.payload['started_at'],'closed_at':r.payload.get('closed_at')} for r in sorted(rows,key=lambda r:r.payload['started_at'],reverse=True)[:100]]}

@router.post('/publisher/robots/{robot_id}/heartbeat')
def publisher_heartbeat(robot_id:str,data:CameraPublisherHeartbeat,user=Depends(integrator),db=Depends(get_db)):
    robot,p=publisher_robot(db,robot_id,user)
    if data.device_id!=p['device_id'] or data.policy_revision!=p['revision'] or data.privacy_revision!=p['privacy_revision']:raise HTTPException(409,'Publisher binding or privacy policy revision mismatch')
    previous=item(db,robot,'camera_publisher')
    old_instance=previous.payload.get('publisher_instance_id') if previous else None
    if previous and fresh(previous.payload.get('received_at'),PUBLISHER_TTL) and previous.payload.get('publisher_instance_id')!=data.publisher_instance_id:raise HTTPException(409,'Another publisher instance owns this camera')
    if data.frame and not fresh(data.frame.captured_at,FRAME_TTL):raise HTTPException(422,'Frame telemetry must be current and clock-qualified')
    payload={**data.model_dump(mode='json'),'publisher_user_id':user.id,'received_at':now()};save(db,robot,'camera_publisher',payload)
    if old_instance and old_instance!=data.publisher_instance_id:
        for row in sessions(db,robot):close(db,row,'Publisher restarted')
    cleanup(db);return {'status':'accepted','transmission_required':bool(sessions(db,robot)),'lease_seconds':PUBLISHER_TTL,'local_ai_inference':'independent'}

@router.get('/publisher/robots/{robot_id}/demand')
def demand(robot_id:str,user=Depends(integrator),db=Depends(get_db)):
    robot,p=publisher_robot(db,robot_id,user);cleanup(db);active=sessions(db,robot)
    requests=list(db.scalars(select(ManagementRecord).where(ManagementRecord.kind=='camera_evidence',ManagementRecord.property_id==robot.property_id)))
    return {'robot_id':robot.id,'transmission_required':bool(active) and publisher_online(db,robot),'viewer_count':len(active),'lease_seconds':PUBLISHER_TTL,'policy_revision':p['revision'],'privacy_revision':p['privacy_revision'],'privacy_scope':p.get('privacy_scope'),'target':TARGET,'audio_enabled':False,'local_ai_inference':'independent',
      'sessions':[{'id':r.subject_id,'offer_sdp':r.payload.get('offer_sdp'),'answer_received':bool(r.payload.get('answer_sdp')),'evidence_requests':[e.payload for e in requests if e.payload.get('session_id')==r.subject_id and e.payload.get('status')=='requested' and fresh(e.payload.get('requested_at'),30)]} for r in active]}

@router.post('/publisher/sessions/{session_id}/answer')
def publisher_answer(session_id:str,data:CameraSDP,user=Depends(integrator),db=Depends(get_db)):
    row,robot,p=publisher_session(db,session_id,user);validate_sdp(data.sdp,'sendonly')
    if not row.payload.get('offer_sdp'):raise HTTPException(409,'No offer is pending')
    if row.payload.get('answer_sdp'):raise HTTPException(409,'Answer already provided')
    session_patch(db,row,{'answer_sdp':data.sdp});return {'status':'ready'}

@router.post('/publisher/sessions/{session_id}/frame')
def publisher_frame(session_id:str,data:CameraFrame,user=Depends(integrator),db=Depends(get_db)):
    row,robot,p=publisher_session(db,session_id,user)
    if not row.payload.get('answer_sdp'):raise HTTPException(409,'A negotiated video session is required')
    if not fresh(data.captured_at,FRAME_TTL):raise HTTPException(422,'Frame metadata must be current')
    previous=row.payload.get('frame')
    if previous and date(previous['captured_at'])>data.captured_at:raise HTTPException(409,'Out-of-order frame metadata refused')
    session_patch(db,row,{'frame':data.model_dump(mode='json')});return {'status':'accepted'}

@router.post('/publisher/sessions/{session_id}/evidence-receipt')
def evidence_receipt(session_id:str,data:CameraEvidenceReceipt,user=Depends(integrator),db=Depends(get_db)):
    row,robot,p=publisher_session(db,session_id,user);e=item(db,robot,'camera_evidence',data.evidence_request_id)
    if not e or e.payload.get('session_id')!=session_id:raise HTTPException(404,'Evidence request not found')
    authorized_evidence(db,e.subject_id,db.get(User,e.payload['user_id']))
    if e.payload['status']!='requested':raise HTTPException(409,'Evidence request already acknowledged')
    if not fresh(e.payload['requested_at'],30):raise HTTPException(409,'Evidence request expired')
    if data.status=='captured' and (not data.captured_at or date(e.payload['captured_at'])!=data.captured_at or not fresh(data.captured_at,30) or data.frame_id!=e.payload['frame_id'] or not data.sha256):raise HTTPException(422,'A fresh, matching frame and content digest are required')
    e.payload={**e.payload,**data.model_dump(mode='json'),'acknowledged_at':now(),'storage_status':'publisher_retained' if data.status=='captured' else 'not_captured'}
    audit(db,robot.property_id,user.id,'camera.evidence.'+data.status,robot.id,{'evidence_request_id':e.subject_id,'session_id':session_id,'storage_status':e.payload['storage_status']});return e.payload

@router.post('/publisher/sessions/{session_id}/evidence/{evidence_id}/image',status_code=201)
async def publisher_evidence_image(session_id:str,evidence_id:str,file:UploadFile=File(...),frame_id:str=Form(...),captured_at:str=Form(...),user=Depends(integrator),db=Depends(get_db)):
    session,robot,p=publisher_session(db,session_id,user);e=item(db,robot,'camera_evidence',evidence_id)
    if not e or e.payload.get('session_id')!=session_id:raise HTTPException(404,'Evidence request not found')
    requesting_user=db.get(User,e.payload['user_id']);authorized_evidence(db,evidence_id,requesting_user)
    if e.payload.get('status') not in ['requested','captured'] or e.payload.get('storage_status')=='stored':raise HTTPException(409,'Evidence request cannot accept an image')
    if not fresh(e.payload.get('requested_at'),30):raise HTTPException(409,'Evidence request expired')
    if frame_id!=e.payload.get('frame_id') or not date(captured_at) or date(captured_at)!=date(e.payload.get('captured_at')):raise HTTPException(422,'Evidence frame identity does not match the authorized request')
    raw=await file.read(2*1024*1024+1)
    if len(raw)>2*1024*1024:raise HTTPException(413,'Evidence image exceeds two MiB')
    try:
        with Image.open(io.BytesIO(raw)) as image:
            if image.format not in ['JPEG','PNG'] or image.width<1 or image.height<1 or image.width>640 or image.height>480 or getattr(image,'n_frames',1)!=1:raise ValueError('Unsupported evidence image geometry or format')
            image.load();clean=Image.new('RGB',image.size);clean.paste(image.convert('RGB'));out=io.BytesIO();clean.save(out,format='JPEG',quality=85);encoded=out.getvalue()
    except (UnidentifiedImageError,OSError,ValueError,Image.DecompressionBombError) as exc:raise HTTPException(422,'Provide one valid JPEG or PNG frame no larger than 640×480') from exc
    root=(RUNTIME/'camera-evidence').resolve();root.mkdir(mode=0o700,parents=True,exist_ok=True);filename=uid('frame-')+'.jpg';path=root/filename
    with open(path,'xb') as target:os.chmod(path,0o600);target.write(encoded)
    e.payload={**e.payload,'status':'captured','storage_status':'stored','storage_file':filename,'sha256':hashlib.sha256(encoded).hexdigest(),'width':image.width,'height':image.height,'acknowledged_at':now()}
    audit(db,robot.property_id,user.id,'camera.evidence.stored',robot.id,{'session_id':session_id,'evidence_request_id':evidence_id,'width':image.width,'height':image.height})
    return evidence_public(e)

async def run_camera_cleanup():
    while True:
        await asyncio.sleep(5)
        try:
            with SessionLocal() as db:cleanup(db);db.commit()
        except Exception:
            import logging
            logging.getLogger(__name__).exception('Camera session cleanup failed')
