import json,hashlib,math
from datetime import datetime,timezone
from fastapi import HTTPException
from sqlalchemy import select, func
from .db import now,uid
from .models import *
from .contracts import InspectionEvent

TRANSITIONS={
 'REPORTED':{'UNDER_REVIEW','ASSIGNED','REJECTED'},
 'UNDER_REVIEW':{'ASSIGNED','REJECTED'},
 'ASSIGNED':{'IN_PROGRESS','AWAITING_VERIFICATION','UNDER_REVIEW'},
 'IN_PROGRESS':{'AWAITING_VERIFICATION','ASSIGNED'},
 'AWAITING_VERIFICATION':{'VERIFYING'},
 'VERIFYING':{'REOPENED','HUMAN_REVIEW','VERIFIED','AWAITING_VERIFICATION'},
 'VERIFIED':{'CLOSED','REOPENED','HUMAN_REVIEW'},
 'REOPENED':{'ASSIGNED','IN_PROGRESS','AWAITING_VERIFICATION'},
 'HUMAN_REVIEW':{'AWAITING_VERIFICATION','REOPENED'},
 'CLOSED':{'REOPENED'},'REJECTED':{'UNDER_REVIEW'}
}
CATEGORIES=['corridor_obstruction','garbage','water_leakage','electrical_issue','wall_damage','floor_damage','cleaning_request','other','plastic_bottle','cardboard_box','suspected_wall_crack','suspected_water_accumulation','suspected_moisture_damage']

def dump(obj):
    return {c.name:getattr(obj,c.name) for c in obj.__table__.columns}

def audit(db,property_id,actor_id,action,entity_id,detail=None):
    db.add(AuditLog(property_id=property_id,actor_id=actor_id,action=action,entity_id=entity_id,detail=detail or {}))

def notify_ticket(db,ticket,message,event_key=None):
    from .resident_api import notify_event,STATUS_TITLES
    for c in db.scalars(select(Complaint).where(Complaint.ticket_id==ticket.id,Complaint.status.not_in(['withdrawn','rejected']))):
        notify_event(db,ticket.property_id,c.resident_id,STATUS_TITLES.get(ticket.status,'Request update'),message,c.id,(event_key+':'+c.id) if event_key else None)
    from .worker_services import notify_ticket_workers,notify_managers
    notify_ticket_workers(db,ticket,message,event_key)
    notify_managers(db,ticket.property_id,STATUS_TITLES.get(ticket.status,'Work order update'),message,ticket.id,event_key or 'ticket-update:'+uid())

def transition(db,ticket,status,actor_id,reason,evidence_id=None):
    if status not in TRANSITIONS.get(ticket.status,set()):raise HTTPException(409,f'Cannot move from {ticket.status} to {status}')
    if not reason or not reason.strip():raise HTTPException(422,'A reason is required')
    previous=ticket.status
    ticket.status=status;ticket.updated_at=now()
    history=TicketHistory(id=uid('H-'),property_id=ticket.property_id,ticket_id=ticket.id,actor_id=actor_id,from_status=previous,to_status=status,reason=reason.strip(),evidence_id=evidence_id)
    db.add(history)
    audit(db,ticket.property_id,actor_id,'ticket.transition',ticket.id,{'from':previous,'to':status,'reason':reason})
    labels={'AWAITING_VERIFICATION':'Repair has been reported complete. A follow-up check is pending.','REOPENED':'The follow-up check found the problem still needs attention. Your request is open again.','VERIFIED':'A follow-up check supports the repair. Manager confirmation is pending.','CLOSED':'Your request has been resolved and confirmed by the property manager.','HUMAN_REVIEW':'The follow-up evidence needs a person to review it.'}
    notify_ticket(db,ticket,labels.get(status,'Your request is now '+status.lower().replace('_',' ')+'.'),'history:'+history.id)

def evidence_for(db,ref,property_id):
    if not ref:return None
    ev=db.get(Evidence,ref)
    if not ev or ev.property_id!=property_id:raise HTTPException(422,'Evidence reference does not belong to this property')
    return ev

def get_or_create_ticket(db,property_id,checkpoint_id,category,source,actor_id=None):
    t=db.scalar(select(Ticket).where(Ticket.property_id==property_id,Ticket.checkpoint_id==checkpoint_id,Ticket.category==category,Ticket.status.not_in(['CLOSED','REJECTED'])).order_by(Ticket.created_at))
    if t:return t,False
    property_record=db.get(Property,property_id)
    default_priority=(property_record.settings or {}).get('default_priority','normal') if property_record else 'normal'
    if default_priority not in ['low','normal','high','urgent']:default_priority='normal'
    t=Ticket(id=uid('TK-'),property_id=property_id,title=category.replace('_',' ').capitalize(),category=category,checkpoint_id=checkpoint_id,status='REPORTED',priority=default_priority,source=source)
    db.add(t);db.flush()
    db.add(TicketHistory(property_id=property_id,ticket_id=t.id,actor_id=actor_id,from_status=None,to_status='REPORTED',reason='New issue recorded'))
    audit(db,property_id,actor_id,'ticket.created',t.id)
    return t,True

def verification_outcome(event,original,current,original_payload=None):
    reasons=[]
    if current is None:return 'CAMERA_UNAVAILABLE',['No current capture is available']
    if original is None:return 'INSUFFICIENT_EVIDENCE',['Original evidence is missing']
    if event.viewpoint_match is False:return 'VIEWPOINT_MISMATCH',['Current view does not match the inspection viewpoint']
    if event.viewpoint_match is not True:return 'UNCERTAIN',['Viewpoint match has not been established']
    if event.visibility_quality!='good':return 'INSUFFICIENT_EVIDENCE',['Visibility is not sufficient for verification']
    if event.calibration_status!='verified':return 'UNCERTAIN',['Camera calibration has not been verified']
    if current.id==original.id or current.sha256==original.sha256:return 'INSUFFICIENT_EVIDENCE',['A new independent capture is required']
    if event.confidence is None or event.confidence<.8:return 'UNCERTAIN',['Confidence is missing or below 0.80']
    if event.present is None:return 'UNCERTAIN',['Presence was not assessed']
    if original_payload:
        if event.camera_orientation!=original_payload.get('camera_orientation'):return 'VIEWPOINT_MISMATCH',['Camera direction differs from original']
        p=original_payload.get('robot_pose');q=event.robot_pose
        if not p or not q:return 'INSUFFICIENT_EVIDENCE',['Capture poses are missing']
        yaw_error=abs(math.atan2(math.sin(q.yaw-p['yaw']),math.cos(q.yaw-p['yaw'])))
        if math.hypot(q.x-p['x'],q.y-p['y'])>1.0 or yaw_error>.35:return 'VIEWPOINT_MISMATCH',['Capture pose is outside 1 m / 0.35 rad tolerance']
        if original_payload.get('data_source')!=event.data_source.value:return 'UNCERTAIN',['Evidence sources differ; human review required']
        if event.calibration_id!=original_payload.get('calibration_id'):return 'UNCERTAIN',['Camera calibration revision changed']
    if event.detection_category.startswith('suspected_'):return 'UNCERTAIN',['Experimental category requires human review']
    return ('STILL_PRESENT',['The issue is still visible in current evidence']) if event.present else ('RESOLVED',['Fresh matched-view evidence supports resolution; manager confirmation is required'])

def ingest(db,event:InspectionEvent,actor_id=None):
    payload=event.model_dump(mode='json',exclude=({'bounding_boxes'} if not event.bounding_boxes else set())|({'observation_mode'} if event.observation_mode=='active' else set()))
    digest=hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
    existing=db.scalar(select(Observation).where(Observation.event_id==event.event_id))
    if existing:
        if existing.payload_hash!=digest:raise HTTPException(409,'Event ID reused with a different payload')
        return existing,False
    age=(datetime.now(timezone.utc)-event.timestamp).total_seconds()
    if age < -30 or age>86400:raise HTTPException(422,'Capture timestamp is future-dated or older than 24 hours')
    if event.data_source.value=='physical':raise HTTPException(403,'Physical capture ingestion is disabled in this simulation build')
    cp=db.get(Checkpoint,event.checkpoint_id);robot=db.get(Robot,event.robot_id)
    if not cp or not robot or cp.property_id!=event.property_id or robot.property_id!=event.property_id:raise HTTPException(422,'Unknown or mismatched robot / checkpoint / property')
    if cp.access_scope!='shared' or not cp.active or cp.x is None or cp.y is None:raise HTTPException(403,'Private or inactive locations cannot receive robot inspection events')
    floor=db.get(Floor,cp.floor_id)
    if robot.floor_id!=cp.floor_id or event.map_id!=floor.map_id or event.map_revision!=floor.map_revision:raise HTTPException(409,'Map, floor or revision mismatch')
    ev=evidence_for(db,event.evidence_reference,event.property_id)
    if ev and ev.source!=event.data_source.value:raise HTTPException(422,'Evidence source does not match event provenance')
    if ev and ev.created_at>event.timestamp.isoformat():
        # Upload receipt can legitimately follow capture time; capture freshness is checked separately.
        pass
    mission=None;ticket=None
    if event.mission_id:
        mission=db.get(Mission,event.mission_id)
        if not mission or mission.property_id!=event.property_id or mission.robot_id!=event.robot_id or event.checkpoint_id not in mission.checkpoint_ids:raise HTTPException(422,'Mission correlation mismatch')
        if event.observation_mode=='passive':
            if mission.type!='material_delivery' or mission.status not in ['RUNNING','COMPLETED']:raise HTTPException(409,'Passive observations require a correlated active or completed delivery journey')
        elif mission.status!='COMPLETED':raise HTTPException(409,'Evidence requires completed checkpoint mission')
        if event.timestamp.isoformat() < (mission.started_at or mission.created_at):raise HTTPException(422,'Capture predates the mission')
        if mission.map_id!=event.map_id or mission.map_revision!=event.map_revision:raise HTTPException(409,'Mission map revision mismatch')
        if event.observation_mode!='passive' and mission.type not in ['inspection','reinspection']:raise HTTPException(422,'Inspection event requires inspection mission')
        prior=db.scalar(select(Observation).where(Observation.mission_id==mission.id,Observation.checkpoint_id==cp.id))
        if prior and event.observation_mode!='passive':raise HTTPException(409,'This mission checkpoint already has an observation')
        ticket=db.get(Ticket,mission.ticket_id) if mission.ticket_id and event.observation_mode!='passive' else None
        if ticket and ticket.category!=event.detection_category:raise HTTPException(422,'Detection category does not match mission ticket')
    if event.observation_mode=='passive' and not mission:raise HTTPException(422,'Passive inspection requires a delivery mission identifier')
    if not ticket and event.present is True:
        ticket,_=get_or_create_ticket(db,event.property_id,cp.id,event.detection_category,event.data_source.value,actor_id)
    obs=Observation(id=uid('OBS-'),property_id=event.property_id,event_id=event.event_id,robot_id=event.robot_id,mission_id=event.mission_id,ticket_id=ticket.id if ticket else None,evidence_id=ev.id if ev else None,checkpoint_id=cp.id,category=event.detection_category,payload=payload,payload_hash=digest)
    db.add(obs);db.flush()
    if event.observation_mode=='passive':
        from .delivery import Delivery,DeliveryEvent
        delivery=db.scalar(select(Delivery).where(Delivery.mission_id==mission.id))
        if not delivery:raise HTTPException(422,'Passive observation requires a registered material delivery')
        db.add(DeliveryEvent(property_id=event.property_id,delivery_id=delivery.id,actor_id=actor_id,kind='passive_inspection',to_status=delivery.status,details={'observation_id':obs.id,'source':event.data_source.value,'note':'Passive observation recorded for manager review; navigation and delivery state unchanged.'}))
    if ticket and mission and mission.type=='reinspection':
        if ticket.status!='VERIFYING':raise HTTPException(409,'Ticket is no longer verifying')
        original=db.get(Evidence,ticket.original_evidence_id) if ticket.original_evidence_id else None
        original_obs=db.scalar(select(Observation).where(Observation.ticket_id==ticket.id,Observation.evidence_id==ticket.original_evidence_id).order_by(Observation.created_at))
        outcome,reasons=verification_outcome(event,original,ev,original_obs.payload if original_obs else None)
        if original and event.timestamp.isoformat()<=original.created_at:outcome,reasons='INSUFFICIENT_EVIDENCE',['Capture must be newer than original evidence']
        v=Verification(id=uid('VR-'),property_id=event.property_id,ticket_id=ticket.id,observation_id=obs.id,original_evidence_id=ticket.original_evidence_id,current_evidence_id=ev.id if ev else None,outcome=outcome,reasons=reasons,source=event.data_source.value)
        db.add(v)
        target='REOPENED' if outcome=='STILL_PRESENT' else 'VERIFIED' if outcome=='RESOLVED' else 'HUMAN_REVIEW'
        transition(db,ticket,target,actor_id,'; '.join(reasons),ev.id if ev else None)
    elif ticket:
        if ev and ticket.original_evidence_id is None and event.present is True:ticket.original_evidence_id=ev.id
        if ticket.status=='REPORTED':transition(db,ticket,'UNDER_REVIEW',actor_id,'Inspection evidence received',ev.id if ev else None)
    audit(db,event.property_id,actor_id,'observation.ingested',obs.id,{'source':event.data_source.value,'event_id':event.event_id})
    return obs,True

def mission_event(db,m,kind,message):
    db.add(MissionEvent(property_id=m.property_id,mission_id=m.id,kind=kind,message=message))

def capabilities(db,robot_id):
    return list(db.scalars(select(Capability.name).where(Capability.robot_id==robot_id,Capability.enabled==True)))

def robot_dump(db,r):
    active=db.scalar(select(Mission).where(Mission.robot_id==r.id,Mission.status=='RUNNING'))
    stamp=r.last_seen
    stale=not stamp or (datetime.now(timezone.utc)-datetime.fromisoformat(stamp)).total_seconds()>5
    connection='stale' if stale and r.connection=='online' else r.connection
    floor=db.get(Floor,r.floor_id)
    return {**dump(r),'timestamp':r.last_seen,'map_id':floor.map_id,'map_revision':floor.map_revision,'operational_status':r.status,'robot_id':r.id,'connection':connection,'pose':{'x':r.x,'y':r.y,'yaw':r.yaw,'frame_id':'map'} if not stale and r.connection=='online' and None not in [r.x,r.y,r.yaw] else None,'capabilities':capabilities(db,r.id),'current_mission_id':active.id if active else None,'simulation':r.source=='simulated','battery_percent':r.battery,'data_source':r.source,'device_health':__import__('app.device_telemetry',fromlist=['robot_device_health']).robot_device_health(db,r.id)}

def ticket_dump(db,t):
    cp=db.get(Checkpoint,t.checkpoint_id);floor=db.get(Floor,cp.floor_id)
    tech=db.get(Technician,t.technician_id) if t.technician_id else None
    return {**dump(t),'worker_submission':bool(db.scalar(select(WorkerUpdate.id).where(WorkerUpdate.ticket_id==t.id,WorkerUpdate.kind=='complete').limit(1))),'location_scope':cp.access_scope,'location':cp.name,'floor_id':floor.id,'building_id':floor.building_id,'floor_name':floor.name,'technician_name':tech.name if tech else None,'allowed_transitions':sorted(TRANSITIONS[t.status]),'complaint_count':db.scalar(select(func.count()).select_from(Complaint).where(Complaint.ticket_id==t.id))}
