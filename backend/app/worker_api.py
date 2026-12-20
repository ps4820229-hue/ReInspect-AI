"""Assigned maintenance work, attributed evidence and manager-only verification."""
import hashlib,json
from datetime import datetime,timezone
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException
from fastapi.responses import FileResponse,Response
from PIL import Image
import io
from pydantic import Field
from sqlalchemy import select,delete,or_
from .db import get_db,now,uid,RUNTIME
from .models import *
from .security import worker,manager,properties,scope,record,verify_password,hash_password
from .services import dump,audit,transition,CATEGORIES
from .resident_access import Input
from .worker_access import technician_view
from .worker_services import (worker_identity,working,availability,refresh_available,notify,notify_managers,
                              ticket_settings,verification_eligibility,ACTIVE_STATES)
router=APIRouter(prefix='/api/v1')

def assigned(db,id,user):
 tech=worker_identity(db,user);scope(db,user,tech.property_id)
 a=db.get(Assignment,id)
 if not a:a=db.scalar(select(Assignment).where(Assignment.ticket_id==id,Assignment.technician_id==tech.id).order_by(Assignment.created_at.desc(),Assignment.id.desc()))
 if not a or a.technician_id!=tech.id or a.property_id!=tech.property_id:raise HTTPException(404,'Assignment not found')
 return a,db.get(Ticket,a.ticket_id),tech

def current_assignment(db,a,t):
 return t.technician_id==a.technician_id and a.state in ACTIVE_STATES and db.scalar(select(Assignment.id).where(Assignment.ticket_id==t.id,Assignment.state.in_(ACTIVE_STATES)).order_by(Assignment.created_at.desc(),Assignment.id.desc()))==a.id

def task_actions(db,a,t):
 if not current_assignment(db,a,t) or t.status in ['CLOSED','REJECTED']:return []
 if t.status=='REOPENED':return ['start','support']
 if a.state=='offered' and t.status=='ASSIGNED':return ['accept','decline']
 if a.state=='accepted' and t.status=='ASSIGNED':return ['start','support']
 if a.state=='in_progress' and t.status=='IN_PROGRESS':return ['progress','pause','complete','support']
 if a.state=='on_hold' and t.status=='IN_PROGRESS':return ['resume','support']
 return []

def task_view(db,a,t,tech):
 cp=db.get(Checkpoint,t.checkpoint_id);f=db.get(Floor,cp.floor_id);b=db.get(Building,f.building_id);op=ticket_settings(db,t);current=current_assignment(db,a,t)
 c=db.scalar(select(Complaint).where(Complaint.ticket_id==t.id,Complaint.status.not_in(['withdrawn','rejected'])).order_by(Complaint.created_at))
 updates=list(db.scalars(select(WorkerUpdate).where(WorkerUpdate.assignment_id==a.id).order_by(WorkerUpdate.created_at)))
 attachments=[];seen=set()
 def attach(id,kind):
  if not id or id in seen:return
  ev=db.get(Evidence,id)
  if not ev or ev.property_id!=a.property_id or not ev.media_type.startswith('image/'):return
  seen.add(id);attachments.append({'id':id,'kind':kind,'url':f'/api/v1/worker/tasks/{a.id}/evidence/{id}','created_at':ev.created_at})
 attach(t.original_evidence_id,'before')
 if c:
  for id in ([c.evidence_id] if c.evidence_id else [])+(c.attachment_ids or []):attach(id,'before')
 for u in updates:
  for id in u.evidence_ids:attach(id,'after' if u.kind=='complete' else 'progress')
 if current:
  for v in db.scalars(select(Verification).where(Verification.ticket_id==t.id)):
   attach(v.current_evidence_id,'verification')
 state='DECLINED' if a.state=='declined' else 'REASSIGNED' if a.state=='superseded' else 'CLOSED' if t.status=='CLOSED' else 'REJECTED' if t.status=='REJECTED' else 'REOPENED' if t.status=='REOPENED' else {'accepted':'ACCEPTED','on_hold':'ON_HOLD'}.get(a.state,t.status)
 histories=list(db.scalars(select(TicketHistory).where(TicketHistory.ticket_id==t.id).order_by(TicketHistory.created_at)))
 if not current:histories=[h for h in histories if not a.completed_at or h.created_at<=a.completed_at]
 closed_at=next((h.created_at for h in reversed(histories) if h.to_status=='CLOSED'),None) if state=='CLOSED' else None
 support=list(db.scalars(select(SupportRequest).where(SupportRequest.assignment_id==a.id).order_by(SupportRequest.created_at.desc())))
 verification=db.scalar(select(Verification).where(Verification.ticket_id==t.id).order_by(Verification.created_at.desc())) if current else None
 review=db.scalar(select(ReinspectionRequest).where(ReinspectionRequest.assignment_id==a.id).order_by(ReinspectionRequest.created_at.desc()))
 coords=None
 mapped=db.scalar(select(ManagementRecord).where(ManagementRecord.property_id==t.property_id,ManagementRecord.kind=='map',ManagementRecord.subject_id==f.id))
 if cp.access_scope=='shared' and cp.active and cp.x is not None and cp.y is not None and mapped:coords={'x':cp.x,'y':cp.y,'floor_id':f.id,'map_available':True}
 return {'id':a.id,'assignment_id':a.id,'ticket_id':t.id,'reference':t.id,'property_id':t.property_id,'title':t.title,'category':t.category,'priority':t.priority,'status':state,'ticket_status':t.status,'assignment_state':a.state,'revision':a.revision,'ticket_revision':t.revision,'current':current,'actions':task_actions(db,a,t),'description':c.description if c else t.title,'location':cp.name,'scope':cp.access_scope,'building':b.name,'building_id':b.id,'floor':f.name,'floor_id':f.id,'coordinates':coords,'manager_instructions':op.get('instructions',''),'location_instructions':c.additional_instructions if c and current else '', 'safety_instructions':(db.get(Property,t.property_id).settings or {}).get('worker_safety_instructions','Follow property access and safety procedures. Stop work and contact management if conditions are unsafe.'),'assigned_at':a.created_at,'accepted_at':a.accepted_at,'started_at':a.started_at,'submitted_at':a.completed_at if a.state=='repair_submitted' else None,'due_at':op.get('due_at'),'closed_at':closed_at,'completion_duration_minutes':round((datetime.fromisoformat(a.completed_at)-datetime.fromisoformat(a.started_at)).total_seconds()/60,1) if a.completed_at and a.started_at and a.state=='repair_submitted' else None,'assignment_source':'Property management','hold_reason':a.hold_reason,'evidence_exception_reason':a.evidence_exception_reason,'attachments':attachments,'progress':[{'id':u.id,'kind':u.kind,'note':u.note,'evidence_ids':u.evidence_ids,'details':u.details,'created_at':u.created_at,'author':'Worker' if db.get(User,u.actor_id).role=='worker' else 'Manager'} for u in updates],'timeline':[{'status':h.to_status,'timestamp':h.created_at,'message':h.to_status.replace('_',' ').capitalize()} for h in histories],'support_requests':[dump(s) for s in support],'verification':{'method':review.method,'status':review.status,'reasons':review.eligibility_reasons,'outcome':verification.outcome if verification else None,'reviewed_at':review.reviewed_at} if review else None,'resolution_notes':t.resolution_notes if t.status=='CLOSED' else None}

@router.get('/worker/tasks')
def tasks(user=Depends(worker),db=Depends(get_db)):
 tech=worker_identity(db,user);scope(db,user,tech.property_id)
 return [task_view(db,a,db.get(Ticket,a.ticket_id),tech) for a in db.scalars(select(Assignment).where(Assignment.technician_id==tech.id,Assignment.property_id.in_(properties(db,user))).order_by(Assignment.created_at.desc()))]
@router.get('/worker/history')
def history(user=Depends(worker),db=Depends(get_db)):
 return [t for t in tasks(user,db) if t['status'] in ['CLOSED','REJECTED','REOPENED','DECLINED','REASSIGNED'] or t['assignment_state']=='repair_submitted']
@router.get('/worker/tasks/{id}')
def task(id:str,user=Depends(worker),db=Depends(get_db)):
 a,t,tech=assigned(db,id,user);return task_view(db,a,t,tech)
@router.get('/worker/tasks/{id}/evidence/{evidence_id}')
def task_evidence(id:str,evidence_id:str,thumbnail:bool=False,user=Depends(worker),db=Depends(get_db)):
 a,t,tech=assigned(db,id,user)
 if evidence_id not in [e['id'] for e in task_view(db,a,t,tech)['attachments']]:raise HTTPException(404,'Photograph not found')
 e=db.get(Evidence,evidence_id);path=RUNTIME/'evidence'/e.filename
 if not path.is_file():raise HTTPException(404,'Photograph unavailable')
 if thumbnail and e.media_type in ['image/jpeg','image/png','image/webp']:
  with Image.open(path) as image:
   image.thumbnail((320,240));out=io.BytesIO();image.convert('RGB').save(out,format='JPEG',quality=75)
  return Response(out.getvalue(),media_type='image/jpeg',headers={'Cache-Control':'private, no-store'})
 return FileResponse(path,media_type=e.media_type,headers={'Cache-Control':'private, no-store'})

def evidence_check(db,ids,user,pid):
 if len(ids)!=len(set(ids)):raise HTTPException(422,'Remove duplicate photographs')
 for id in ids:
  e=db.get(Evidence,id)
  if not e or e.owner_id!=user.id or e.property_id!=pid or e.source!='recorded' or e.media_type not in ['image/jpeg','image/png','image/webp']:raise HTTPException(422,'Use your own recorded photographs for this property')

class TaskAction(Input):
 action:Literal['accept','decline','start','progress','pause','resume','complete']
 revision:int=Field(ge=1,strict=True)
 ticket_revision:int=Field(ge=1,strict=True)
 note:str=Field(default='',max_length=4000)
 evidence_ids:list[str]=Field(default_factory=list,max_length=5)
 hold_reason:Literal['materials_unavailable','resident_unavailable','restricted_access','additional_technician','safety_concern','other']|None=None
 materials_used:list[dict]=Field(default_factory=list,max_length=20)
 observations:str=Field(default='',max_length=2000)
 follow_up:str=Field(default='',max_length=2000)
 idempotency_key:str=Field(min_length=8,max_length=80,pattern=r'^[A-Za-z0-9_-]+$')
@router.post('/worker/tasks/{id}/actions')
def action(id:str,data:TaskAction,user=Depends(worker),db=Depends(get_db)):
 a,t,tech=assigned(db,id,user);key=user.id+':'+data.idempotency_key;body=data.model_dump(exclude={'revision','ticket_revision','idempotency_key'});fingerprint=hashlib.sha256(json.dumps(body,sort_keys=True,separators=(',',':')).encode()).hexdigest()
 existing=db.scalar(select(WorkerUpdate).where(WorkerUpdate.submission_key==key))
 if existing:
  if existing.assignment_id!=a.id or existing.payload_fingerprint!=fingerprint:raise HTTPException(409,'Submission key was reused with different content')
  return task_view(db,a,t,tech)
 if data.action not in task_actions(db,a,t):raise HTTPException(409,'This action is not available for the current assignment')
 if a.revision!=data.revision or t.revision!=data.ticket_revision:raise HTTPException(409,'The assignment changed. Refresh before continuing.')
 evidence_check(db,data.evidence_ids,user,t.property_id)
 if data.action in ['decline','progress','pause','complete'] and len(data.note.strip())<3:raise HTTPException(422,'Enter a clear work note or reason')
 if data.action=='pause' and not data.hold_reason:raise HTTPException(422,'Choose a reason for pausing work')
 if data.action=='complete':
  if len(data.note.strip())<10:raise HTTPException(422,'Describe the work performed using at least 10 characters')
  if not data.evidence_ids and not a.evidence_exception_reason:raise HTTPException(422,'Attach an after-repair photograph or obtain a documented manager evidence exception')
  for item in data.materials_used:
   if set(item)-{'name','quantity','unit'} or not isinstance(item.get('name'),str) or not item['name'].strip() or len(item['name'])>160:raise HTTPException(422,'Enter a valid material name, quantity and unit')
   if not isinstance(item.get('unit'),str) or not item['unit'].strip() or len(item['unit'])>40:raise HTTPException(422,'Enter a valid material unit')
   qty=item.get('quantity')
   if isinstance(qty,bool) or not isinstance(qty,(int,float)) or not 0<qty<=100000:raise HTTPException(422,'Material quantities must be positive finite numbers')
 if data.action=='accept':a.state='accepted';a.accepted_at=now()
 elif data.action=='decline':
  a.state='declined';a.completed_at=now();t.technician_id=None;transition(db,t,'UNDER_REVIEW',user.id,'The assigned worker declined; manager reassignment is required.')
 elif data.action=='start':
  a.state='in_progress';a.started_at=a.started_at or now();a.hold_reason=None;tech.availability='busy'
  transition(db,t,'IN_PROGRESS',user.id,'Worker started the assigned repair')
 elif data.action=='pause':a.state='on_hold';a.hold_reason=data.hold_reason
 elif data.action=='resume':a.state='in_progress';a.hold_reason=None;tech.availability='busy'
 u=WorkerUpdate(id=uid('WU-'),property_id=t.property_id,assignment_id=a.id,ticket_id=t.id,technician_id=tech.id,actor_id=user.id,kind=data.action,note=data.note.strip() or {'accept':'Assignment accepted.','start':'Work started.','resume':'Work resumed.'}.get(data.action,'Work updated.'),evidence_ids=data.evidence_ids,details={'materials_used':data.materials_used,'observations':data.observations.strip(),'follow_up':data.follow_up.strip(),'hold_reason':data.hold_reason},submission_key=key,payload_fingerprint=fingerprint);db.add(u);db.flush()
 if data.action=='complete':
  a.state='repair_submitted';a.completed_at=now();a.notes=data.note.strip();a.evidence_id=data.evidence_ids[0] if data.evidence_ids else None;t.resolution_notes=data.note.strip();transition(db,t,'AWAITING_VERIFICATION',user.id,'Worker submitted repair evidence for independent verification',a.evidence_id)
  eligibility=verification_eligibility(db,t);db.add(ReinspectionRequest(property_id=t.property_id,ticket_id=t.id,assignment_id=a.id,repair_update_id=u.id,method=eligibility['method'],eligibility_reasons=eligibility['reasons'],status='pending_manager'))
 if data.action in ['pause','resume']:
  from .resident_api import notify_event
  for c in db.scalars(select(Complaint).where(Complaint.ticket_id==t.id,Complaint.status.not_in(['withdrawn','rejected']))):notify_event(db,t.property_id,c.resident_id,'Repair paused' if data.action=='pause' else 'Repair resumed','Repair is paused while property management reviews the next steps.' if data.action=='pause' else 'The assigned team has resumed work on your request.',c.id,'worker-update:'+u.id+':'+c.id)
 notify_managers(db,t.property_id,{'accept':'Assignment accepted','decline':'Assignment declined','start':'Worker started repair','progress':'Worker progress update','pause':'Work paused','resume':'Work resumed','complete':'Repair evidence submitted'}[data.action],u.note,t.id,'worker-update:'+u.id)
 audit(db,t.property_id,user.id,'worker.task_'+data.action,a.id,{'ticket_id':t.id,'update_id':u.id,'attribution':'worker'});db.flush();refresh_available(db,tech);db.flush();return task_view(db,a,t,tech)

class MaterialItem(Input):
 name:str=Field(min_length=1,max_length=160)
 quantity:float=Field(gt=0,le=100000,strict=True)
 unit:str=Field(default='pieces',min_length=1,max_length=40)
 category:str=Field(default='maintenance_supplies',min_length=1,max_length=80)
class SupportInput(Input):
 notes:str=Field(default='',max_length=2000)
 idempotency_key:str=Field(min_length=8,max_length=80,pattern=r'^[A-Za-z0-9_-]+$')
 kind:Literal['materials','assistance','clarification','reassignment']
 reason:str=Field(min_length=3,max_length=2000)
 items:list[MaterialItem]=Field(default_factory=list,max_length=20)
 urgency:Literal['low','normal','high','urgent']='normal'
 evidence_id:str|None=None
 destination_checkpoint_id:str|None=None
@router.post('/worker/tasks/{id}/support',status_code=201)
def support(id:str,data:SupportInput,user=Depends(worker),db=Depends(get_db)):
 a,t,tech=assigned(db,id,user);key=user.id+':'+data.idempotency_key;fingerprint=hashlib.sha256(json.dumps(data.model_dump(exclude={'idempotency_key'}),sort_keys=True,separators=(',',':')).encode()).hexdigest()
 existing=db.scalar(select(SupportRequest).where(SupportRequest.submission_key==key))
 if existing:
  if existing.assignment_id!=a.id or existing.payload_fingerprint!=fingerprint:raise HTTPException(409,'Request key reused with different content')
  return dump(existing)
 if 'support' not in task_actions(db,a,t):raise HTTPException(409,'Support requests are available only for your current active assignment')
 if data.kind=='materials' and not data.items:raise HTTPException(422,'Add at least one material')
 if data.kind!='materials' and data.items:raise HTTPException(422,'Material items belong only to a supplies request')
 if data.evidence_id:evidence_check(db,[data.evidence_id],user,t.property_id)
 if data.destination_checkpoint_id:
  cp=record(db,Checkpoint,data.destination_checkpoint_id,user)
  if cp.property_id!=t.property_id or not cp.active or cp.access_scope!='shared':raise HTTPException(422,'Choose an authorised shared location; private units cannot be delivery destinations')
 r=SupportRequest(id=uid('SUP-'),property_id=t.property_id,assignment_id=a.id,ticket_id=t.id,technician_id=tech.id,requested_by=user.id,kind=data.kind,reason=data.reason.strip(),items=[item.model_dump() for item in data.items],urgency=data.urgency,evidence_id=data.evidence_id,destination_checkpoint_id=data.destination_checkpoint_id,status='REQUESTED',submission_key=key,payload_fingerprint=fingerprint);db.add(r);db.flush()
 if r.kind=='materials':
  from .delivery import ensure_delivery
  linked=ensure_delivery(db,r,user.id)
  if data.notes:linked.plan={'request_notes':data.notes.strip()}
 notify_managers(db,t.property_id,'Worker '+data.kind+' request',r.reason,t.id,'support:'+r.id);audit(db,t.property_id,user.id,'worker.support_requested',r.id,{'kind':r.kind,'ticket_id':t.id});return dump(r)
class SupportDecision(Input):
 action:Literal['approve','reject','provided','clarify','cancel']
 revision:int=Field(ge=1,strict=True)
 reason:str=Field(min_length=3,max_length=2000)
@router.post('/manager/worker-support/{id}/decision')
def support_decision(id:str,data:SupportDecision,user=Depends(manager),db=Depends(get_db)):
 r=record(db,SupportRequest,id,user)
 if r.revision!=data.revision:raise HTTPException(409,'This request changed. Refresh before deciding.')
 if r.kind=='materials':
  from .delivery import ensure_delivery,decision as delivery_decision,Decision,emit
  delivery=ensure_delivery(db,r,user.id)
  if data.action in ['approve','reject','cancel']:
   delivery_decision(delivery.id,Decision(action=data.action,revision=delivery.revision,reason=data.reason),user,db)
   db.flush();return dump(r)
  if data.action=='clarify' and delivery.status in ['REQUESTED','APPROVED']:
   r.status='CLARIFICATION';r.manager_note=data.reason.strip();r.updated_at=now();r.decided_by=user.id
   emit(db,delivery,delivery.status,user.id,'clarification_requested',data.reason)
   notify(db,r.property_id,r.requested_by,'Manager clarification requested',data.reason,r.ticket_id,'support-clarify:'+uid());db.flush();return dump(r)
  raise HTTPException(409,'Manage preparation, cancellation and receipt through Material deliveries')
 allowed={'approve':(['REQUESTED','CLARIFICATION'],'APPROVED'),'reject':(['REQUESTED','CLARIFICATION'],'REJECTED'),'provided':(['APPROVED'],'PROVIDED'),'clarify':(['REQUESTED','APPROVED'],'CLARIFICATION'),'cancel':(['REQUESTED','CLARIFICATION','APPROVED'],'CANCELLED')}
 stages,target=allowed[data.action]
 if r.status not in stages:raise HTTPException(409,'This decision is not available at the current stage')
 r.status=target;r.manager_note=data.reason.strip();r.decided_by=user.id;r.updated_at=now();db.flush()
 notify(db,r.property_id,r.requested_by,{'APPROVED':'Request approved','REJECTED':'Request declined','PROVIDED':'Materials or assistance provided','CLARIFICATION':'Manager clarification requested','CANCELLED':'Support request cancelled'}[target],r.manager_note,r.ticket_id,'support-decision:'+r.id+':'+str(r.revision));audit(db,r.property_id,user.id,'worker.support_'+data.action,r.id,{'reason':data.reason});return dump(r)
@router.get('/manager/worker-support')
def manager_support(property_id:str,user=Depends(manager),db=Depends(get_db)):
 scope(db,user,property_id);return [dump(r) for r in db.scalars(select(SupportRequest).where(SupportRequest.property_id==property_id).order_by(SupportRequest.created_at.desc()))]
@router.get('/manager/worker-progress')
def manager_progress(property_id:str,user=Depends(manager),db=Depends(get_db)):
 scope(db,user,property_id)
 return {'updates':[{**dump(u),'worker_name':db.get(Technician,u.technician_id).name} for u in db.scalars(select(WorkerUpdate).where(WorkerUpdate.property_id==property_id).order_by(WorkerUpdate.created_at.desc()))], 'reviews':[dump(r) for r in db.scalars(select(ReinspectionRequest).where(ReinspectionRequest.property_id==property_id).order_by(ReinspectionRequest.created_at.desc()))]}

@router.get('/worker/workspace')
def workspace(user=Depends(worker),db=Depends(get_db)):
 tech=worker_identity(db,user);scope(db,user,tech.property_id);p=db.get(Property,tech.property_id)
 return {'worker':{**technician_view(db,tech),'effective_availability':availability(db,tech)},'properties':[{'id':p.id,'name':p.name}],'contacts':[{'property_id':p.id,**(p.settings or {}).get('resident_contact',{'name':'Property management','email':'','mobile':''})}], 'buildings':[{'id':b.id,'name':b.name,'property_id':b.property_id} for b in db.scalars(select(Building).where(Building.property_id==p.id))],'floors':[{'id':f.id,'building_id':f.building_id,'name':f.name} for f in db.scalars(select(Floor).where(Floor.property_id==p.id))],'checkpoints':[{'id':c.id,'name':c.name,'floor_id':c.floor_id,'property_id':c.property_id} for c in db.scalars(select(Checkpoint).where(Checkpoint.property_id==p.id,Checkpoint.access_scope=='shared',Checkpoint.active==True))],'categories':CATEGORIES[:8],'announcements':[dump(a) for a in db.scalars(select(PropertyAnnouncement).where(PropertyAnnouncement.property_id==p.id,PropertyAnnouncement.active==True,or_(PropertyAnnouncement.expires_at==None,PropertyAnnouncement.expires_at>now())))]}
class AvailabilityInput(Input):availability:Literal['available','busy','on_break','off_duty']
@router.post('/worker/availability')
def set_availability(data:AvailabilityInput,user=Depends(worker),db=Depends(get_db)):
 tech=worker_identity(db,user);scope(db,user,tech.property_id);active=working(db,tech.id)
 if active and data.availability=='available':raise HTTPException(409,'An active task makes you busy. Complete or pause work and coordinate availability with management.')
 if data.availability in ['on_break','off_duty'] and any(a.state=='in_progress' for a in active):raise HTTPException(409,'Pause active work with a reason before changing your availability')
 tech.availability=data.availability;refresh_available(db,tech);audit(db,tech.property_id,user.id,'worker.availability_changed',tech.id,{'availability':data.availability});return {'availability':availability(db,tech)}

@router.get('/worker/profile')
def profile(user=Depends(worker),db=Depends(get_db)):
 from .main import public_user
 t=worker_identity(db,user);p=db.get(Property,t.property_id)
 return {'user':public_user(db,user),'worker':{**technician_view(db,t),'effective_availability':availability(db,t)},'contacts':[{'property_id':p.id,**(p.settings or {}).get('resident_contact',{'name':'Property management','email':'','mobile':''})}],'privacy':'Only assigned work and your own work history are available. Resident contact details, unrelated reports, fleet telemetry and robot controls are restricted.'}
class WorkerPreferences(Input):
 name:str|None=Field(default=None,min_length=2,max_length=100)
 photo_evidence_id:str|None=None
 notifications:bool|None=None
 theme:Literal['light','dark','system']|None=None
 language:Literal['en','ta']|None=None
@router.patch('/worker/profile')
def preferences(data:WorkerPreferences,user=Depends(worker),db=Depends(get_db)):
 tech=worker_identity(db,user);prefs={**(user.preferences or {})}
 if data.name is not None:
  if len(data.name.strip())<2:raise HTTPException(422,'Enter your full name')
  user.name=data.name.strip();tech.name=user.name
 for key in ['notifications','theme','language']:
  value=getattr(data,key)
  if value is not None:prefs[key]=value
 if 'photo_evidence_id' in data.model_fields_set:
  if data.photo_evidence_id:evidence_check(db,[data.photo_evidence_id],user,tech.property_id)
  prefs['photo_evidence_id']=data.photo_evidence_id
 user.preferences=prefs;audit(db,tech.property_id,user.id,'worker.profile_updated',tech.id,{'fields':list(data.model_fields_set)});db.flush();return profile(user,db)
class WorkerPassword(Input):
 current_password:str=Field(min_length=1,max_length=200)
 password:str=Field(min_length=12,max_length=200)
 password_confirmation:str=Field(min_length=12,max_length=200)
@router.post('/worker/password')
def change_password(data:WorkerPassword,user=Depends(worker),db=Depends(get_db)):
 if data.password!=data.password_confirmation:raise HTTPException(422,'Passwords do not match')
 if not verify_password(data.current_password,user.password_hash):raise HTTPException(422,'Current password is incorrect')
 user.password_hash=hash_password(data.password);db.execute(delete(Session).where(Session.user_id==user.id));t=worker_identity(db,user);audit(db,t.property_id,user.id,'worker.password_changed',user.id);return {'ok':True,'message':'Password changed. Sign in again.'}

from .resident_api import InboxAction,inbox_action
@router.get('/worker/notifications')
def worker_notifications(user=Depends(worker),db=Depends(get_db)):
 rows=[]
 for n in db.scalars(select(Notification).where(Notification.user_id==user.id,Notification.property_id.in_(properties(db,user)),Notification.deleted_at==None).order_by(Notification.created_at.desc())):
  ticket=db.get(Ticket,n.ticket_id) if n.ticket_id else None;checkpoint=db.get(Checkpoint,ticket.checkpoint_id) if ticket else None
  template='assignment_new' if (n.event_key or '').startswith('assignment:') else 'deadline' if (n.event_key or '').startswith('due:') else None
  rows.append({'id':n.id,'title':n.title or 'Work update','message':n.message,'read':n.read,'created_at':n.created_at,'ticket_id':n.ticket_id,'task_id':n.ticket_id,'property_id':n.property_id,'location':checkpoint.name if checkpoint else None,'category':ticket.category if ticket else None,'template_key':template})
 return rows
@router.post('/worker/notifications/actions')
def worker_inbox(data:InboxAction,user=Depends(worker),db=Depends(get_db)):return inbox_action(data,user,db)
@router.get('/manager/worker-inbox')
def manager_inbox(property_id:str,user=Depends(manager),db=Depends(get_db)):
 scope(db,user,property_id);return [{'id':n.id,'title':n.title,'message':n.message,'read':n.read,'created_at':n.created_at,'ticket_id':n.ticket_id} for n in db.scalars(select(Notification).where(Notification.user_id==user.id,Notification.property_id==property_id,Notification.ticket_id!=None,Notification.deleted_at==None).order_by(Notification.created_at.desc()))]
@router.post('/manager/worker-inbox/actions')
def manager_inbox_actions(data:InboxAction,user=Depends(manager),db=Depends(get_db)):return inbox_action(data,user,db)

class EvidenceException(Input):
 approved:bool=Field(strict=True)
 reason:str=Field(min_length=10,max_length=2000)
@router.post('/manager/worker-assignments/{id}/evidence-exception')
def evidence_exception(id:str,data:EvidenceException,user=Depends(manager),db=Depends(get_db)):
 a=record(db,Assignment,id,user);t=db.get(Ticket,a.ticket_id)
 if not current_assignment(db,a,t) or t.status in ['CLOSED','REJECTED','VERIFIED']:raise HTTPException(409,'This assignment is not eligible for an evidence exception')
 a.evidence_exception_reason=data.reason.strip() if data.approved else None;a.evidence_exception_by=user.id if data.approved else None
 audit(db,a.property_id,user.id,'worker.evidence_exception',a.id,{'approved':data.approved,'reason':data.reason});tech=db.get(Technician,a.technician_id)
 if tech.user_id:notify(db,a.property_id,tech.user_id,'Evidence requirements updated',data.reason,t.id,'evidence-exception:'+uid())
 return {'ok':True,'reason':a.evidence_exception_reason}
class HumanReview(Input):
 revision:int=Field(ge=1,strict=True)
 outcome:Literal['resolved','still_present','needs_review']
 reason:str=Field(min_length=10,max_length=2000)
 inspection_method:str=Field(min_length=10,max_length=2000)
 evidence_id:str|None=None
 attested:bool=Field(strict=True)
@router.post('/manager/work-orders/{id}/human-verification')
def human_review(id:str,data:HumanReview,user=Depends(manager),db=Depends(get_db)):
 t=record(db,Ticket,id,user)
 if not data.attested:raise HTTPException(422,'Independent inspection attestation is required')
 if t.revision!=data.revision:raise HTTPException(409,'The work order changed. Refresh before reviewing.')
 if t.status not in ['AWAITING_VERIFICATION','HUMAN_REVIEW']:raise HTTPException(409,'A submitted repair awaiting independent verification is required')
 u=db.scalar(select(WorkerUpdate).where(WorkerUpdate.ticket_id==t.id,WorkerUpdate.kind=='complete').order_by(WorkerUpdate.created_at.desc()))
 if not u:raise HTTPException(409,'A worker repair submission is required')
 a=db.get(Assignment,u.assignment_id)
 if not a.completed_at or a.state!='repair_submitted' or t.technician_id!=a.technician_id:raise HTTPException(409,'Review the current completed assignment')
 ev=db.get(Evidence,data.evidence_id) if data.evidence_id else None
 if ev:
  evidence_check(db,[ev.id],user,t.property_id)
  old_ids=set(u.evidence_ids+([t.original_evidence_id] if t.original_evidence_id else []));hashes={e.sha256 for e in db.scalars(select(Evidence).where(Evidence.id.in_(old_ids)))}
  if ev.created_at<=a.completed_at or ev.id in old_ids or ev.sha256 in hashes:raise HTTPException(409,'Use a new independent manager photograph uploaded after repair submission')
 elif not a.evidence_exception_reason:raise HTTPException(422,'Upload an independent review photograph or document the approved no-photograph inspection alternative')
 previous=t.status;target={'resolved':'VERIFIED','still_present':'REOPENED','needs_review':'HUMAN_REVIEW'}[data.outcome]
 v=Verification(id=uid('HV-'),property_id=t.property_id,ticket_id=t.id,original_evidence_id=t.original_evidence_id,current_evidence_id=ev.id if ev else None,outcome={'resolved':'RESOLVED','still_present':'STILL_PRESENT','needs_review':'UNCERTAIN'}[data.outcome],reasons=['Independent human inspection; no automated model certification.',data.inspection_method.strip(),data.reason.strip()]+(['Approved photograph exception: '+a.evidence_exception_reason] if not ev else []),source='recorded',manager_decision='pending' if data.outcome=='resolved' else 'disputed',manager_id=user.id,decision_at=now());db.add(v)
 t.status=target;t.updated_at=now()
 h=TicketHistory(id=uid('H-'),property_id=t.property_id,ticket_id=t.id,actor_id=user.id,from_status=previous,to_status=target,reason='Independent human review: '+data.inspection_method.strip()+'. '+data.reason.strip(),evidence_id=ev.id if ev else None);db.add(h)
 for review in db.scalars(select(ReinspectionRequest).where(ReinspectionRequest.repair_update_id==u.id)):
  review.status='reviewed';review.reviewed_by=user.id;review.reviewed_at=now()
 from .services import notify_ticket
 notify_ticket(db,t,{'resolved':'Independent review supports the repair. Final manager approval is pending.','still_present':'The independent review found the issue still needs work.','needs_review':'Further independent review is needed.'}[data.outcome],'history:'+h.id)
 audit(db,t.property_id,user.id,'worker.human_verification',v.id,{'ticket_id':t.id,'outcome':data.outcome,'inspection_method':data.inspection_method.strip(),'attested':True,'evidence_id':data.evidence_id});db.flush();return {'ok':True,'verification_id':v.id,'status':t.status,'revision':t.revision,'final_closure_required':data.outcome=='resolved'}

@router.get('/worker/tasks/{id}/map')
def destination_map(id:str,user=Depends(worker),db=Depends(get_db)):
 import math
 from pathlib import Path
 from PIL import ImageDraw
 a,t,tech=assigned(db,id,user);cp=db.get(Checkpoint,t.checkpoint_id)
 if cp.access_scope!='shared' or not cp.active or cp.x is None or cp.y is None:raise HTTPException(404,'No mapped shared destination is available')
 mapping=db.scalar(select(ManagementRecord).where(ManagementRecord.property_id==t.property_id,ManagementRecord.kind=='map',ManagementRecord.subject_id==cp.floor_id))
 if not mapping:raise HTTPException(404,'No approved property map is available')
 data=mapping.payload;path=RUNTIME/'maps'/Path(data['filename']).name
 if not path.is_file():raise HTTPException(404,'Map unavailable')
 ox,oy,yaw=data['origin'];dx=cp.x-ox;dy=cp.y-oy;px=(math.cos(yaw)*dx+math.sin(yaw)*dy)/data['resolution'];py=data['height']-(-math.sin(yaw)*dx+math.cos(yaw)*dy)/data['resolution']
 if not (0<=px<data['width'] and 0<=py<data['height']):raise HTTPException(409,'The destination is outside the current property map')
 with Image.open(path) as source:
  image=source.convert('RGB');scale=min(1,1024/max(image.size));image=image.resize((max(1,round(image.width*scale)),max(1,round(image.height*scale))));draw=ImageDraw.Draw(image);x=px*scale;y=py*scale;draw.ellipse((x-9,y-9,x+9,y+9),fill='#F95700',outline='#111315',width=2);draw.line((x-14,y,x+14,y),fill='#111315',width=1);draw.line((x,y-14,x,y+14),fill='#111315',width=1);out=io.BytesIO();image.save(out,format='PNG')
 return Response(out.getvalue(),media_type='image/png',headers={'Cache-Control':'private,no-store'})
