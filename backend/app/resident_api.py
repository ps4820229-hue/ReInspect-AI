"""Resident-facing maintenance workflows. No fleet or movement capabilities."""
import hashlib,json,re
from datetime import datetime,timezone,timedelta
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel,ConfigDict,Field,AwareDatetime,model_validator
from sqlalchemy import select,delete,or_,update
from .db import get_db,now,uid,RUNTIME
from .models import (User,Property,Building,Floor,Unit,Membership,Checkpoint,Complaint,Ticket,TicketHistory,
                     Evidence,Notification,Feedback,ResidentMessage,PropertyAnnouncement,Assignment,Verification,Session)
from .security import resident,manager,current_user,properties,scope,record,hash_password,verify_password
from .services import CATEGORIES,dump,audit,get_or_create_ticket,transition
from .resident_access import membership_public,normal_contact,utc,limiter
router=APIRouter(prefix='/api/v1')
class Input(BaseModel):model_config=ConfigDict(extra='forbid',allow_inf_nan=False)

STATUS_TITLES={'REPORTED':'Request received','UNDER_REVIEW':'Manager reviewing','ASSIGNED':'Technician assigned','IN_PROGRESS':'Repair started','AWAITING_VERIFICATION':'Repair completed','VERIFYING':'Inspection scheduled','VERIFIED':'Inspection completed','HUMAN_REVIEW':'Further review needed','CLOSED':'Issue resolved','REOPENED':'Request reopened','REJECTED':'Request declined','WITHDRAWN':'Request withdrawn'}

def notify_event(db,property_id,user_id,title,message,complaint_id=None,event_key=None):
 if event_key and db.scalar(select(Notification.id).where(Notification.user_id==user_id,Notification.event_key==event_key)):return
 db.add(Notification(property_id=property_id,user_id=user_id,title=title,message=message,complaint_id=complaint_id,event_key=event_key))

def own_request(db,id,user):
 c=record(db,Complaint,id,user)
 if c.resident_id!=user.id:raise HTTPException(404,'Request not found')
 return c

def attachment_check(db,ids,user,property_id):
 if len(ids)!=len(set(ids)):raise HTTPException(422,'Remove duplicate photographs')
 for id in ids:
  e=db.get(Evidence,id)
  if not e or e.owner_id!=user.id or e.property_id!=property_id or not e.media_type.startswith('image/'):raise HTTPException(422,'Use your own photographs uploaded for this property')
 return ids

def request_status(db,c):
 return 'WITHDRAWN' if c.status=='withdrawn' else 'REJECTED' if c.status=='rejected' else db.get(Ticket,c.ticket_id).status

def message_view(m,user_id):
 return {'id':m.id,'property_id':m.property_id,'user_id':m.user_id,'complaint_id':m.complaint_id,'kind':m.kind,'text':m.text,'author':'You' if m.actor_id==user_id else 'Property management','created_at':m.created_at,'attachment_ids':m.attachment_ids}

def request_view(db,c):
 t=db.get(Ticket,c.ticket_id);cp=db.get(Checkpoint,c.checkpoint_id);floor=db.get(Floor,cp.floor_id);building=db.get(Building,floor.building_id);unit=db.get(Unit,c.unit_id) if c.unit_id else None
 status=request_status(db,c);actions=[]
 if status=='REPORTED' and c.status=='new':actions+=['edit','withdraw']
 if status not in ['CLOSED','REJECTED','WITHDRAWN']:actions+=['add_information']
 if status=='CLOSED':actions+=['confirm','feedback','reopen']
 if status=='REJECTED':actions+=['reconsider']
 attachments=[];seen=set()
 def add(id,kind):
  if not id or id in seen:return
  e=db.get(Evidence,id)
  if not e or e.property_id!=c.property_id:return
  seen.add(id);attachments.append({'id':id,'url':f'/api/v1/resident/requests/{c.id}/evidence/{id}','kind':kind,'created_at':e.created_at,'media_type':e.media_type})
 for id in list(dict.fromkeys(([c.evidence_id] if c.evidence_id else [])+(c.attachment_ids or []))):add(id,'before')
 messages=list(db.scalars(select(ResidentMessage).where(ResidentMessage.complaint_id==c.id,ResidentMessage.user_id==c.resident_id).order_by(ResidentMessage.created_at)))
 for m in messages:
  for id in m.attachment_ids or []:add(id,'additional')
 for a in db.scalars(select(Assignment).where(Assignment.ticket_id==t.id,Assignment.completed_at!=None)):add(a.evidence_id,'after')
 for v in db.scalars(select(Verification).where(Verification.ticket_id==t.id)):add(v.current_evidence_id,'after')
 from .models import WorkerUpdate
 for update in db.scalars(select(WorkerUpdate).where(WorkerUpdate.ticket_id==t.id,WorkerUpdate.kind=='complete')):
  for id in update.evidence_ids:add(id,'after')
 history=list(db.scalars(select(TicketHistory).where(TicketHistory.ticket_id==t.id).order_by(TicketHistory.created_at)))
 timeline=[{'status':h.to_status,'timestamp':h.created_at,'message':STATUS_TITLES.get(h.to_status,h.to_status.replace('_',' ').capitalize())} for h in history]
 if c.status=='withdrawn':timeline.append({'status':'WITHDRAWN','timestamp':next((m.created_at for m in reversed(messages) if m.kind=='withdrawn'),c.created_at),'message':'Request withdrawn'})
 return {'id':c.id,'property_id':c.property_id,'category':c.category,'description':c.description,'additional_instructions':c.additional_instructions,'created_at':c.created_at,'updated_at':t.updated_at,'revision':c.revision,'scope':c.scope,'unit':unit.name if unit else None,'unit_id':c.unit_id,'location':cp.name,'checkpoint_id':c.checkpoint_id,'building':building.name,'building_id':building.id,'floor':floor.name,'floor_id':floor.id,'status':status,'complaint_status':c.status,'rejection_reason':c.rejection_reason,'evidence_id':c.evidence_id,'evidence_ids':c.attachment_ids or ([c.evidence_id] if c.evidence_id else []),'resolution_summary':t.resolution_notes if status=='CLOSED' else None,'actions':actions,'attachments':attachments,'timeline':timeline,'messages':[message_view(m,c.resident_id) for m in messages],'feedback':[{'rating':f.rating,'comment':f.comment,'created_at':f.created_at} for f in db.scalars(select(Feedback).where(Feedback.complaint_id==c.id,Feedback.user_id==c.resident_id))]}

def notification_view(db,n):
 c=db.get(Complaint,n.complaint_id) if n.complaint_id else None;cp=db.get(Checkpoint,c.checkpoint_id) if c else None
 title=n.title
 if not title:
  lower=n.message.lower()
  title=next((title for word,title in [('received','Request received'),('assigned','Technician assigned'),('resolved','Issue resolved'),('open again','Request reopened'),('progress','Repair started'),('follow-up','Inspection update'),('complete','Repair completed')] if word in lower),'Manager response')
 return {'id':n.id,'property_id':n.property_id,'title':title,'message':n.message,'read':n.read,'created_at':n.created_at,'complaint_id':n.complaint_id,'location':cp.name if cp else None,'category':c.category if c else None}

def inbox(db,user):
 return list(db.scalars(select(Notification).where(Notification.user_id==user.id,Notification.property_id.in_(properties(db,user)),Notification.deleted_at==None).order_by(Notification.created_at.desc(),Notification.id)))

@router.get('/resident/workspace')
def workspace(user=Depends(resident),db=Depends(get_db)):
 ids=properties(db,user);members=list(db.scalars(select(Membership).where(Membership.user_id==user.id,Membership.property_id.in_(ids))))
 return {'properties':[{'id':p.id,'name':p.name} for p in db.scalars(select(Property).where(Property.id.in_(ids)))],
         'buildings':[dump(b) for b in db.scalars(select(Building).where(Building.property_id.in_(ids)))],
         'floors':[{'id':f.id,'property_id':f.property_id,'building_id':f.building_id,'name':f.name} for f in db.scalars(select(Floor).where(Floor.property_id.in_(ids)))],
         'checkpoints':[{'id':c.id,'property_id':c.property_id,'floor_id':c.floor_id,'name':c.name,'active':c.active} for c in db.scalars(select(Checkpoint).where(Checkpoint.property_id.in_(ids),Checkpoint.access_scope=='shared',Checkpoint.active==True))],
         'categories':CATEGORIES[:8],'memberships':[membership_public(db,m) for m in members],
         'announcements':[dump(a) for a in db.scalars(select(PropertyAnnouncement).where(PropertyAnnouncement.property_id.in_(ids),PropertyAnnouncement.active==True,or_(PropertyAnnouncement.expires_at==None,PropertyAnnouncement.expires_at>now())).order_by(PropertyAnnouncement.created_at.desc()))],
         'contacts':[{'property_id':p.id,**(p.settings or {}).get('resident_contact',{'name':'Property management','email':'','mobile':''})} for p in db.scalars(select(Property).where(Property.id.in_(ids)))],
         'requests':[request_view(db,c) for c in db.scalars(select(Complaint).where(Complaint.resident_id==user.id,Complaint.property_id.in_(ids)).order_by(Complaint.created_at.desc()))],
         'notifications':[notification_view(db,n) for n in inbox(db,user)]}

class RequestCreate(Input):
 property_id:str;category:str
 scope:Literal['shared','private_unit']='shared'
 checkpoint_id:str|None=None
 description:str=Field(min_length=8,max_length=4000)
 additional_instructions:str=Field(default='',max_length=2000)
 evidence_ids:list[str]=Field(default_factory=list,max_length=5)
 idempotency_key:str=Field(min_length=8,max_length=80,pattern=r'^[A-Za-z0-9_-]+$')
@router.post('/resident/requests',status_code=201)
def create_request(data:RequestCreate,user=Depends(resident),db=Depends(get_db)):
 scope(db,user,data.property_id)
 if data.category not in CATEGORIES[:8]:raise HTTPException(422,'Choose an issue category')
 if len(data.description.strip())<8:raise HTTPException(422,'Describe the issue using at least 8 characters')
 body=data.model_dump(exclude={'idempotency_key'});body['description']=data.description.strip();body['additional_instructions']=data.additional_instructions.strip()
 fingerprint=hashlib.sha256(json.dumps(body,sort_keys=True,separators=(',',':')).encode()).hexdigest()
 id='RQ-'+hashlib.sha256((user.id+data.idempotency_key).encode()).hexdigest()[:16]
 old=db.get(Complaint,id)
 if old:
  if old.resident_id!=user.id or old.submission_fingerprint!=fingerprint:raise HTTPException(409,'Submission key was already used with different content')
  return request_view(db,old)
 attachment_check(db,data.evidence_ids,user,data.property_id)
 unit_id=None
 if data.scope=='shared':
  cp=record(db,Checkpoint,data.checkpoint_id,user) if data.checkpoint_id else None
  if not cp or cp.property_id!=data.property_id or not cp.active or cp.access_scope!='shared':raise HTTPException(422,'Choose an available shared-area location')
 else:
  if data.checkpoint_id:raise HTTPException(422,'Private requests cannot select a navigation location')
  m=db.scalar(select(Membership).where(Membership.user_id==user.id,Membership.property_id==data.property_id,Membership.state=='active'))
  from .ecosystem_api import assigned_unit
  unit=assigned_unit(db,m)
  if not unit:raise HTTPException(409,'Your manager must assign your unit before you can report a private-unit issue')
  unit_id=unit.id;cp=db.scalar(select(Checkpoint).where(Checkpoint.unit_id==unit.id,Checkpoint.access_scope=='private_unit'))
  if not cp:
   cp=Checkpoint(id=uid('PRIVATE-'),property_id=unit.property_id,floor_id=unit.floor_id,name='Private unit '+unit.name,unit_id=unit.id,x=None,y=None,yaw=0,access_scope='private_unit',active=False);db.add(cp);db.flush()
 t,_=get_or_create_ticket(db,data.property_id,cp.id,data.category,'resident',user.id)
 if not t.original_evidence_id and data.evidence_ids:t.original_evidence_id=data.evidence_ids[0]
 c=Complaint(id=id,property_id=data.property_id,resident_id=user.id,ticket_id=t.id,category=data.category,checkpoint_id=cp.id,description=body['description'],additional_instructions=body['additional_instructions'],scope=data.scope,unit_id=unit_id,evidence_id=data.evidence_ids[0] if data.evidence_ids else None,attachment_ids=data.evidence_ids,submission_fingerprint=fingerprint,status='new')
 db.add(c);db.flush();notify_event(db,c.property_id,user.id,'Request received','Your request has been received. Property management will review it.',c.id,'received:'+c.id)
 from .worker_services import notify_managers
 notify_managers(db,c.property_id,'Resident complaint submitted','A new resident request is ready for management review.',t.id,'complaint-created:'+c.id)
 audit(db,c.property_id,user.id,'complaint.created',c.id,{'ticket_id':t.id,'scope':c.scope});db.flush()
 return request_view(db,c)

@router.get('/resident/requests')
def requests(user=Depends(resident),db=Depends(get_db)):
 return [request_view(db,c) for c in db.scalars(select(Complaint).where(Complaint.resident_id==user.id,Complaint.property_id.in_(properties(db,user))).order_by(Complaint.created_at.desc()))]
@router.get('/resident/requests/{id}')
def request_detail(id:str,user=Depends(resident),db=Depends(get_db)):return request_view(db,own_request(db,id,user))
class RequestEdit(Input):
 revision:int=Field(ge=1,strict=True)
 description:str=Field(min_length=8,max_length=4000)
 additional_instructions:str=Field(default='',max_length=2000)
 evidence_ids:list[str]=Field(default_factory=list,max_length=5)
@router.patch('/resident/requests/{id}')
def edit_request(id:str,data:RequestEdit,user=Depends(resident),db=Depends(get_db)):
 c=own_request(db,id,user)
 if 'edit' not in request_view(db,c)['actions']:raise HTTPException(409,'This request is already being reviewed. Add information instead.')
 if c.revision!=data.revision:raise HTTPException(409,'Request changed. Refresh before editing.')
 if len(data.description.strip())<8:raise HTTPException(422,'Describe the issue using at least 8 characters')
 attachment_check(db,data.evidence_ids,user,c.property_id)
 c.description=data.description.strip();c.additional_instructions=data.additional_instructions.strip();c.attachment_ids=data.evidence_ids;c.evidence_id=data.evidence_ids[0] if data.evidence_ids else None
 db.add(ResidentMessage(property_id=c.property_id,user_id=user.id,actor_id=user.id,complaint_id=c.id,kind='edited',text='Request details updated.',attachment_ids=[]))
 audit(db,c.property_id,user.id,'complaint.edited',c.id);db.flush();return request_view(db,c)
class RequestAction(Input):
 action:Literal['withdraw','confirm','feedback','reopen','reconsider']
 reason:str=Field(default='',max_length=2000)
 score:int|None=Field(default=None,ge=1,le=5,strict=True)
@router.post('/resident/requests/{id}/actions')
def request_action(id:str,data:RequestAction,user=Depends(resident),db=Depends(get_db)):
 c=own_request(db,id,user);t=db.get(Ticket,c.ticket_id)
 if data.action not in request_view(db,c)['actions']:raise HTTPException(409,'This action is not available at the current request stage')
 if data.action in ['withdraw','reopen','reconsider'] and len(data.reason.strip())<3:raise HTTPException(422,'Please give a reason')
 if data.action=='withdraw':
  c.status='withdrawn';db.flush()
  if not db.scalar(select(Complaint.id).where(Complaint.ticket_id==t.id,Complaint.status.not_in(['withdrawn','rejected']))):transition(db,t,'REJECTED',user.id,'Resident withdrew the only active request')
 elif data.action=='reopen':transition(db,t,'REOPENED',user.id,'Resident requested reopening: '+data.reason.strip())
 elif data.action=='reconsider':
  if t.status=='REJECTED':transition(db,t,'UNDER_REVIEW',user.id,'Resident requested reconsideration')
  c.status='reviewed';c.rejection_reason=None
 elif data.action=='feedback':
  if data.score is None:raise HTTPException(422,'Choose a rating from 1 to 5')
  db.add(Feedback(property_id=c.property_id,complaint_id=c.id,user_id=user.id,rating=data.score,comment=data.reason.strip()))
 db.add(ResidentMessage(property_id=c.property_id,complaint_id=c.id,user_id=user.id,actor_id=user.id,kind='withdrawn' if data.action=='withdraw' else data.action,text=data.reason.strip() or ('Resident confirmed the resolution.' if data.action=='confirm' else 'Resolution feedback recorded.'),attachment_ids=[]))
 audit(db,c.property_id,user.id,'complaint.'+data.action,c.id,{'reason':data.reason.strip(),'rating':data.score});db.flush();return request_view(db,c)
class MessageInput(Input):
 text:str=Field(min_length=1,max_length=4000)
 evidence_ids:list[str]=Field(default_factory=list,max_length=5)
@router.post('/resident/requests/{id}/messages',status_code=201)
def request_message(id:str,data:MessageInput,user=Depends(resident),db=Depends(get_db)):
 c=own_request(db,id,user)
 if 'add_information' not in request_view(db,c)['actions']:raise HTTPException(409,'Use the resolution or reconsideration actions for this request')
 if not data.text.strip():raise HTTPException(422,'Enter a message')
 attachment_check(db,data.evidence_ids,user,c.property_id)
 m=ResidentMessage(property_id=c.property_id,complaint_id=c.id,user_id=user.id,actor_id=user.id,kind='resident_message',text=data.text.strip(),attachment_ids=data.evidence_ids);db.add(m)
 audit(db,c.property_id,user.id,'complaint.information_added',c.id);db.flush();return request_view(db,c)
@router.get('/resident/requests/{id}/evidence/{evidence_id}')
def request_evidence(id:str,evidence_id:str,user=Depends(resident),db=Depends(get_db)):
 c=own_request(db,id,user);view=request_view(db,c)
 if evidence_id not in [a['id'] for a in view['attachments']]:raise HTTPException(404,'Photograph not found')
 e=db.get(Evidence,evidence_id);path=RUNTIME/'evidence'/e.filename
 if not path.is_file():raise HTTPException(404,'Photograph unavailable')
 return FileResponse(path,media_type=e.media_type,headers={'Cache-Control':'private, no-store'})

@router.get('/resident/notifications')
def notifications(user=Depends(resident),db=Depends(get_db)):return [notification_view(db,n) for n in inbox(db,user)]
class InboxAction(Input):
 action:Literal['read','unread','read_all','delete','clear_all','undo']
 ids:list[str]=Field(default_factory=list,max_length=1000)
 batch:str|None=Field(default=None,max_length=100)
@router.post('/resident/notifications/actions')
def inbox_action(data:InboxAction,user=Depends(resident),db=Depends(get_db)):
 return scoped_inbox_action(data,user,db)

def scoped_inbox_action(data,user,db,property_id=None):
 query=select(Notification).where(Notification.user_id==user.id,Notification.property_id.in_(properties(db,user)))
 if property_id:
  scope(db,user,property_id);query=query.where(Notification.property_id==property_id)
 if data.action=='undo':
  if not data.batch:raise HTTPException(422,'Choose the deletion to undo')
  limit=(datetime.now(timezone.utc)-timedelta(seconds=30)).isoformat()
  rows=list(db.scalars(query.where(Notification.delete_batch==data.batch,Notification.deleted_at>=limit)))
  if not rows:raise HTTPException(410,'The undo period has ended')
  for n in rows:n.deleted_at=None;n.delete_batch=None
  return {'ok':True,'affected':len(rows)}
 rows=list(db.scalars(query.where(Notification.deleted_at==None)))
 if data.action not in ['clear_all','read_all']:
  if not data.ids:raise HTTPException(422,'Select at least one notification')
  selected=set(data.ids);rows=[n for n in rows if n.id in selected]
  if len(rows)!=len(selected):raise HTTPException(404,'Notification not found')
 batch=uid('DEL-');stamp=now()
 for n in rows:
  if data.action in ['delete','clear_all']:n.deleted_at=stamp;n.delete_batch=batch
  else:n.read=data.action!='unread'
 result={'ok':True,'affected':len(rows)}
 if data.action in ['delete','clear_all']:result.update(batch=batch,undo_until=(datetime.now(timezone.utc)+timedelta(seconds=30)).isoformat())
 return result

@router.get('/resident/profile')
def profile(user=Depends(resident),db=Depends(get_db)):
 from .main import public_user
 ids=properties(db,user)
 return {'user':public_user(db,user),'memberships':[membership_public(db,m) for m in db.scalars(select(Membership).where(Membership.user_id==user.id))],
         'contacts':[{'property_id':p.id,**(p.settings or {}).get('resident_contact',{'name':'Property management','email':'','mobile':''})} for p in db.scalars(select(Property).where(Property.id.in_(ids)))],
         'privacy':'Your requests, photographs and messages are visible to your property management team for maintenance. Other residents cannot view your private reports. Membership details are controlled by your manager.'}
class ProfileUpdate(Input):
 name:str|None=Field(default=None,min_length=2,max_length=100)
 photo_evidence_id:str|None=None
 notifications:bool|None=None
 theme:Literal['light','dark','system']|None=None
 language:Literal['en','ta']|None=None
@router.patch('/resident/profile')
def update_profile(data:ProfileUpdate,user=Depends(resident),db=Depends(get_db)):
 if data.name is not None:
  if len(data.name.strip())<2:raise HTTPException(422,'Enter your full name')
  user.name=data.name.strip()
 prefs={**(user.preferences or {})}
 for key in ['notifications','theme','language']:
  value=getattr(data,key)
  if value is not None:prefs[key]=value
 if 'photo_evidence_id' in data.model_fields_set:
  if data.photo_evidence_id:
   e=db.get(Evidence,data.photo_evidence_id)
   if not e or e.owner_id!=user.id or e.property_id not in properties(db,user) or not e.media_type.startswith('image/'):raise HTTPException(422,'Choose your own uploaded profile photograph')
  prefs['photo_evidence_id']=data.photo_evidence_id
 user.preferences=prefs
 for pid in properties(db,user):audit(db,pid,user.id,'resident.profile_updated',user.id,{'fields':list(data.model_fields_set)})
 db.flush();return profile(user,db)
class PasswordChange(Input):
 current_password:str=Field(min_length=1,max_length=200)
 password:str=Field(min_length=12,max_length=200)
 password_confirmation:str=Field(min_length=12,max_length=200)
@router.post('/resident/password')
def password_change(data:PasswordChange,user=Depends(resident),db=Depends(get_db)):
 if not verify_password(data.current_password,user.password_hash):raise HTTPException(422,'Current password is incorrect')
 if data.password!=data.password_confirmation:raise HTTPException(422,'Passwords do not match')
 user.password_hash=hash_password(data.password);db.execute(delete(Session).where(Session.user_id==user.id))
 for pid in properties(db,user):audit(db,pid,user.id,'resident.password_changed',user.id)
 return {'ok':True,'message':'Password changed. Sign in again on all devices.'}

class ContactMessage(MessageInput):property_id:str
@router.post('/resident/contact',status_code=201)
def contact_message(data:ContactMessage,user=Depends(resident),db=Depends(get_db)):
 scope(db,user,data.property_id);attachment_check(db,data.evidence_ids,user,data.property_id)
 if not data.text.strip():raise HTTPException(422,'Enter a message')
 m=ResidentMessage(property_id=data.property_id,user_id=user.id,actor_id=user.id,kind='resident_message',text=data.text.strip(),attachment_ids=data.evidence_ids);db.add(m);audit(db,data.property_id,user.id,'resident.contact_message',user.id);db.flush();return message_view(m,user.id)
@router.get('/resident/contact')
def contact_history(user=Depends(resident),db=Depends(get_db)):
 return [message_view(m,user.id) for m in db.scalars(select(ResidentMessage).where(ResidentMessage.user_id==user.id,ResidentMessage.complaint_id==None,ResidentMessage.property_id.in_(properties(db,user))).order_by(ResidentMessage.created_at))]
@router.get('/manager/resident-messages')
def manager_messages(property_id:str,user=Depends(manager),db=Depends(get_db)):
 scope(db,user,property_id)
 return [{**message_view(m,m.user_id),'author':'Resident' if m.actor_id==m.user_id else 'Property management','resident_name':db.get(User,m.user_id).name} for m in db.scalars(select(ResidentMessage).where(ResidentMessage.property_id==property_id).order_by(ResidentMessage.created_at.desc()))]
class ManagerMessage(Input):
 property_id:str;user_id:str;complaint_id:str|None=None
 text:str=Field(min_length=1,max_length=4000)
@router.post('/manager/resident-messages',status_code=201)
def manager_message(data:ManagerMessage,user=Depends(manager),db=Depends(get_db)):
 scope(db,user,data.property_id)
 m=db.scalar(select(Membership).where(Membership.user_id==data.user_id,Membership.property_id==data.property_id))
 if not m or db.get(User,m.user_id).role!='resident':raise HTTPException(404,'Resident not found')
 if data.complaint_id:
  c=record(db,Complaint,data.complaint_id,user)
  if c.property_id!=data.property_id or c.resident_id!=data.user_id:raise HTTPException(404,'Request not found')
 if not data.text.strip():raise HTTPException(422,'Enter a message')
 msg=ResidentMessage(property_id=data.property_id,user_id=data.user_id,complaint_id=data.complaint_id,actor_id=user.id,kind='manager_response',text=data.text.strip(),attachment_ids=[]);db.add(msg);db.flush()
 notify_event(db,data.property_id,data.user_id,'Manager response',msg.text,data.complaint_id,'message:'+msg.id)
 audit(db,data.property_id,user.id,'resident.manager_response',msg.id);return message_view(msg,data.user_id)

@router.get('/manager/resident-community')
def community(property_id:str,user=Depends(manager),db=Depends(get_db)):
 scope(db,user,property_id);p=db.get(Property,property_id)
 return {'contact':(p.settings or {}).get('resident_contact',{'name':'Property management','email':'','mobile':''}),'announcements':[dump(a) for a in db.scalars(select(PropertyAnnouncement).where(PropertyAnnouncement.property_id==property_id).order_by(PropertyAnnouncement.created_at.desc()))]}
class Contact(Input):
 name:str=Field(min_length=2,max_length=100)
 email:str=Field(default='',max_length=200)
 mobile:str=Field(default='',max_length=24)
class Announcement(Input):
 title:str=Field(min_length=3,max_length=150)
 body:str=Field(min_length=3,max_length=4000)
 expires_at:AwareDatetime|None=None
class CommunityUpdate(Input):
 property_id:str;contact:Contact|None=None;announcement:Announcement|None=None;deactivate_id:str|None=None
@router.post('/manager/resident-community')
def community_update(data:CommunityUpdate,user=Depends(manager),db=Depends(get_db)):
 scope(db,user,data.property_id);p=db.get(Property,data.property_id)
 if data.contact:
  value=data.contact.model_dump()
  if value['email']:
   kind,value['email']=normal_contact(value['email'])
   if kind!='email':raise HTTPException(422,'Enter an email address')
  if value['mobile']:
   kind,value['mobile']=normal_contact(value['mobile'])
   if kind!='mobile':raise HTTPException(422,'Enter a mobile number')
  p.settings={**(p.settings or {}),'resident_contact':value}
 if data.announcement:
  a=data.announcement
  if a.expires_at and utc(a.expires_at)<=now():raise HTTPException(422,'Choose a future expiry')
  row=PropertyAnnouncement(property_id=p.id,title=a.title.strip(),body=a.body.strip(),expires_at=utc(a.expires_at),published_by=user.id);db.add(row);db.flush()
  for m in db.scalars(select(Membership).join(User,User.id==Membership.user_id).where(Membership.property_id==p.id,Membership.state=='active',User.role.in_(['resident','worker']),User.active==True,or_(Membership.expires_at==None,Membership.expires_at>now()))):notify_event(db,p.id,m.user_id,'Property announcement',row.title,event_key='announcement:'+row.id)
 if data.deactivate_id:
  a=record(db,PropertyAnnouncement,data.deactivate_id,user)
  if a.property_id!=p.id:raise HTTPException(404,'Announcement not found')
  a.active=False
 audit(db,p.id,user.id,'resident.community_updated',p.id,{'contact':data.contact is not None,'announcement':data.announcement is not None,'deactivated':data.deactivate_id});db.flush();return community(p.id,user,db)


class PrivateResolution(Input):
 revision:int=Field(ge=1,strict=True)
 reason:str=Field(min_length=10,max_length=2000)
 evidence_id:str
 attested:Literal[True]
@router.post('/manager/private-unit-requests/{id}/resolve')
def resolve_private_unit(id:str,data:PrivateResolution,user=Depends(manager),db=Depends(get_db)):
 t=record(db,Ticket,id,user);cp=db.get(Checkpoint,t.checkpoint_id)
 if cp.access_scope!='private_unit' or cp.active or cp.x is not None or cp.y is not None:raise HTTPException(409,'Manual private-unit resolution applies only to non-navigable private units')
 if t.revision!=data.revision:raise HTTPException(409,'Work order changed. Refresh before approving.')
 if t.status not in ['AWAITING_VERIFICATION','HUMAN_REVIEW']:raise HTTPException(409,'Repair completion must be recorded before independent human review')
 a=db.scalar(select(Assignment).where(Assignment.ticket_id==t.id,Assignment.completed_at!=None).order_by(Assignment.completed_at.desc()))
 if not a:raise HTTPException(409,'A completed technician assignment is required')
 e=db.get(Evidence,data.evidence_id);before=db.get(Evidence,t.original_evidence_id) if t.original_evidence_id else None
 if not e or e.property_id!=t.property_id or e.owner_id!=user.id or e.source!='recorded' or not e.media_type.startswith('image/'):raise HTTPException(422,'Upload a new manager-owned review photograph for this property')
 if e.created_at<=a.completed_at or e.id==a.evidence_id or (before and e.sha256==before.sha256):raise HTTPException(409,'Use a new independent review photograph uploaded after the recorded repair completion')
 prior=t.status;t.status='CLOSED';t.updated_at=now();t.resolution_notes=data.reason.strip()
 v=Verification(property_id=t.property_id,ticket_id=t.id,original_evidence_id=t.original_evidence_id,current_evidence_id=e.id,outcome='RESOLVED',reasons=['Independent human review of private-unit repair; no automated inspection was performed.',data.reason.strip()],manager_decision='confirmed',manager_id=user.id,decision_at=now(),source='recorded');db.add(v);db.flush()
 h=TicketHistory(id=uid('H-'),property_id=t.property_id,ticket_id=t.id,actor_id=user.id,from_status=prior,to_status='CLOSED',reason='Private-unit repair approved after independent human review: '+data.reason.strip(),evidence_id=e.id);db.add(h)
 audit(db,t.property_id,user.id,'private_unit.human_resolution',t.id,{'attested':True,'evidence_id':e.id,'verification_id':v.id,'method':'independent_human_review'})
 for c in db.scalars(select(Complaint).where(Complaint.ticket_id==t.id,Complaint.status.not_in(['withdrawn','rejected']))):notify_event(db,t.property_id,c.resident_id,'Issue resolved','Your private-unit repair has been reviewed and approved by property management.',c.id,'history:'+h.id+':'+c.id)
 db.flush();return {'ok':True,'status':'CLOSED','verification_id':v.id}
