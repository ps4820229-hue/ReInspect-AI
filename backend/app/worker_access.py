"""Manager-controlled access bound to the existing technician identity."""
import secrets,re
from datetime import datetime,timezone,timedelta
from types import SimpleNamespace
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Request
from pydantic import Field,AwareDatetime
from sqlalchemy import select,update,delete,or_
from .db import get_db,now,uid
from .models import User,Role,Property,Membership,Technician,WorkerInvitation,ContactChallenge,Session,AuditLog
from .security import membership_state,membership_access,manager,current_user,properties,scope,record,hash_password,verify_password,token_hash
from .services import audit,dump
from .resident_access import (Input,Reason,Validate,Redeem,Recover,Reset,normal_contact,contact_user,masked,utc,
                              limiter,make_secrets,invitation_state)
from . import resident_delivery
router=APIRouter(prefix='/api/v1')
SPECIALISATIONS=['Electrical','Plumbing','Housekeeping','Civil maintenance','HVAC','Mechanical maintenance','General maintenance','Other']

def technician_view(db,t):
 u=db.get(User,t.user_id) if t.user_id else None;m=db.scalar(select(Membership).where(Membership.user_id==u.id,Membership.property_id==t.property_id)) if u else None
 state=membership_state(m,u.role) if m else 'not_invited'
 from .worker_services import availability
 return {**dump(t),'effective_availability':availability(db,t) if u else ('available' if t.available else 'unavailable'),'name':u.name if u else t.name,'email':u.email if u else None,'mobile':u.mobile if u else None,'membership_id':m.id if m else None,'membership_state':state,'access_policy':m.access_policy if m else None,'access_granted':membership_access(m,u.role) if m else False,'contact_verified_at':m.contact_verified_at if m else None,'contact_method':m.contact_method if m else None,'rejection_reason':m.rejection_reason if m else None,'property_name':db.get(Property,t.property_id).name}

def invitation_view(db,i):
 t=db.get(Technician,i.technician_id)
 return {'id':i.id,'technician_id':t.id,'property_id':i.property_id,'property_name':db.get(Property,i.property_id).name,'full_name':i.full_name,'contact':i.contact,'contact_kind':i.contact_kind,'employee_id':t.employee_id,'department':t.department,'specialisation':t.specialisation,'employment_type':t.employment_type,'employment_expires_at':i.employment_expires_at,'expires_at':i.expires_at,'state':invitation_state(i),'created_at':i.created_at,'redeemed_at':i.redeemed_at}

def find_invite(db,value,contact):
 i=db.scalar(select(WorkerInvitation).where(or_(WorkerInvitation.token_hash==token_hash(value.strip()),WorkerInvitation.pairing_hash==token_hash(re.sub(r'[\s-]','',value).upper()))))
 if not i:raise HTTPException(404,'Invalid worker invitation or contact details')
 if not secrets.compare_digest(i.contact,normal_contact(contact)[1]):raise HTTPException(404,'Invalid worker invitation or contact details')
 state=invitation_state(i)
 if state!='pending':raise HTTPException(410 if state in ['expired','revoked'] else 409,{'code':'invitation_'+state,'message':'This worker invitation is '+state+'. Contact property management.'})
 if i.employment_expires_at and i.employment_expires_at<=now():raise HTTPException(410,'This employment period has expired')
 return i

class WorkerCreate(Input):
 property_id:str
 technician_id:str|None=None
 full_name:str=Field(min_length=2,max_length=100)
 employee_id:str=Field(min_length=1,max_length=80)
 contact:str=Field(min_length=5,max_length=200)
 department:str=Field(min_length=2,max_length=100)
 specialisation:str=Field(min_length=2,max_length=160)
 employment_type:Literal['employee','contractor','agency','temporary','other']='employee'
 employment_expires_at:AwareDatetime|None=None
 availability:Literal['available','busy','on_break','off_duty']='available'
 expires_in_hours:int=Field(default=24,ge=1,le=168,strict=True)
@router.post('/manager/workers',status_code=201)
def create_worker(data:WorkerCreate,request:Request,user=Depends(manager),db=Depends(get_db)):
 scope(db,user,data.property_id);kind,contact=normal_contact(data.contact);expiry=utc(data.employment_expires_at)
 if expiry and expiry<=now():raise HTTPException(422,'Employment expiry must be in the future')
 if len(data.full_name.strip())<2 or not data.employee_id.strip():raise HTTPException(422,'Enter the worker name and employee ID')
 existing=contact_user(db,kind,contact)
 if existing and existing.role!='worker':raise HTTPException(409,'This contact belongs to a different account role')
 db.execute(update(Property).where(Property.id==data.property_id).values(name=Property.name))
 t=record(db,Technician,data.technician_id,user) if data.technician_id else None
 if t and t.property_id!=data.property_id:raise HTTPException(404,'Technician not found')
 duplicate=db.scalar(select(Technician).where(Technician.property_id==data.property_id,Technician.employee_id==data.employee_id.strip()))
 if duplicate and (not t or duplicate.id!=t.id):raise HTTPException(409,'This employee ID already belongs to a technician. Invite that existing record.')
 if existing:
  linked=db.scalar(select(Technician).where(Technician.user_id==existing.id))
  if linked and (not t or linked.id!=t.id):raise HTTPException(409,'This worker already has a technician record. Use the existing record.')
 if t and t.user_id and (not existing or existing.id!=t.user_id):raise HTTPException(409,'This technician is bound to another worker account')
 if not t:t=Technician(id=uid('TECH-'),property_id=data.property_id,name=data.full_name.strip(),department=data.department);db.add(t);db.flush()
 if db.scalar(select(WorkerInvitation.id).where(WorkerInvitation.technician_id==t.id,WorkerInvitation.state=='pending',WorkerInvitation.expires_at>now())):raise HTTPException(409,'A current invitation exists. Revoke or regenerate it.')
 t.name=data.full_name.strip();t.employee_id=data.employee_id.strip();t.department=data.department.strip();t.specialisation=data.specialisation.strip();t.employment_type=data.employment_type;t.employment_expires_at=expiry;t.availability=data.availability;t.available=data.availability=='available'
 i=WorkerInvitation(property_id=t.property_id,technician_id=t.id,full_name=t.name,contact_kind=kind,contact=contact,employment_expires_at=expiry,expires_at=(datetime.now(timezone.utc)+timedelta(hours=data.expires_in_hours)).isoformat(),created_by=user.id,state='pending')
 secret=make_secrets(i,request,'worker');db.add(i);db.flush();audit(db,t.property_id,user.id,'worker.invitation_created',i.id,{'technician_id':t.id,'expires_at':i.expires_at})
 return {**invitation_view(db,i),**secret,'delivery_sent':False,'notice':'Share securely. Contact verification and manager approval remain required.'}

@router.get('/manager/workers')
def workers(property_id:str,user=Depends(manager),db=Depends(get_db)):
 scope(db,user,property_id)
 return {'workers':[technician_view(db,t) for t in db.scalars(select(Technician).where(Technician.property_id==property_id).order_by(Technician.name))],
         'invitations':[invitation_view(db,i) for i in db.scalars(select(WorkerInvitation).where(WorkerInvitation.property_id==property_id).order_by(WorkerInvitation.created_at.desc()))],
         'activity':[dump(a) for a in db.scalars(select(AuditLog).where(AuditLog.property_id==property_id,AuditLog.action.like('worker.%')).order_by(AuditLog.created_at.desc()).limit(200))],
         'specialisations':SPECIALISATIONS,'delivery':resident_delivery.capabilities()}
@router.post('/manager/worker-invitations/{id}/revoke')
def revoke(id:str,data:Reason,user=Depends(manager),db=Depends(get_db)):
 i=record(db,WorkerInvitation,id,user);db.execute(update(WorkerInvitation).where(WorkerInvitation.id==i.id).values(state='revoked',revoked_at=now()));db.refresh(i)
 if i.redeemed_by:
  m=db.scalar(select(Membership).where(Membership.user_id==i.redeemed_by,Membership.property_id==i.property_id))
  if m and m.state in ['pending_contact','pending_approval']:m.state='revoked';m.rejection_reason=data.reason;db.execute(delete(Session).where(Session.user_id==m.user_id))
 audit(db,i.property_id,user.id,'worker.invitation_revoked',i.id,{'reason':data.reason});return {'ok':True}
@router.post('/manager/worker-invitations/{id}/regenerate')
def regenerate(id:str,request:Request,user=Depends(manager),db=Depends(get_db)):
 i=record(db,WorkerInvitation,id,user)
 if i.redeemed_at or i.redeemed_by:raise HTTPException(409,'Used invitations cannot be regenerated')
 if i.employment_expires_at and i.employment_expires_at<=now():raise HTTPException(409,'Update the employment period through a new invitation')
 holder=SimpleNamespace();secret=make_secrets(holder,request,'worker')
 count=db.execute(update(WorkerInvitation).where(WorkerInvitation.id==i.id,WorkerInvitation.redeemed_at==None,WorkerInvitation.redeemed_by==None,WorkerInvitation.token_hash==i.token_hash,WorkerInvitation.pairing_hash==i.pairing_hash,WorkerInvitation.state==i.state).values(state='pending',revoked_at=None,expires_at=(datetime.now(timezone.utc)+timedelta(hours=24)).isoformat(),token_hash=holder.token_hash,pairing_hash=holder.pairing_hash))
 if count.rowcount!=1:raise HTTPException(409,'Invitation changed. Refresh before trying again.')
 db.execute(update(ContactChallenge).where(ContactChallenge.worker_invitation_id==i.id,ContactChallenge.used_at==None).values(used_at=now()));db.refresh(i);audit(db,i.property_id,user.id,'worker.invitation_regenerated',i.id);return {**invitation_view(db,i),**secret,'delivery_sent':False}
class WorkerDecision(Reason):action:Literal['verify_contact','approve','reject','suspend','reactivate']
@router.post('/manager/workers/{id}/decision')
def decision(id:str,data:WorkerDecision,user=Depends(manager),db=Depends(get_db)):
 t=record(db,Technician,id,user);u=db.get(User,t.user_id) if t.user_id else None
 if not u or u.role!='worker':raise HTTPException(409,'This technician has no worker account')
 m=db.scalar(select(Membership).where(Membership.user_id==u.id,Membership.property_id==t.property_id))
 if not m:raise HTTPException(404,'Worker membership not found')
 if data.action=='verify_contact':
  if not u.email and not u.mobile:raise HTTPException(409,'Record the intended contact before independent verification')
  if m.state not in ['pending_contact','pending_approval','active','inactive']:raise HTTPException(409,'Verification is unavailable in this state')
  m.contact_verified_at=now();m.contact_method='manager_verified'
  if m.state=='pending_contact':m.state='pending_approval'
 elif data.action in ['approve','reactivate']:
  if m.state!=('pending_approval' if data.action=='approve' else 'inactive'):raise HTTPException(409,'Membership is not awaiting this action')
  if not m.contact_verified_at:raise HTTPException(409,'Verify the intended contact independently first')
  if m.expires_at and m.expires_at<=now():raise HTTPException(409,'Employment has expired')
  m.state='active';m.access_policy='approval_required';m.approved_by=user.id;m.approved_at=now();m.rejection_reason=None
 elif data.action=='reject':
  if m.state not in ['pending_contact','pending_approval']:raise HTTPException(409,'Only pending access can be rejected')
  m.state='rejected';m.rejection_reason=data.reason
 else:
  if m.state!='active':raise HTTPException(409,'Only active worker access can be suspended')
  m.state='inactive';m.rejection_reason=data.reason;t.available=False;t.availability='off_duty'
 if data.action in ['reject','suspend']:db.execute(delete(Session).where(Session.user_id==u.id))
 audit(db,t.property_id,user.id,'worker.'+data.action,t.id,{'reason':data.reason,'membership_id':m.id});db.flush();return technician_view(db,t)

@router.post('/worker/auth/invitations/validate')
def validate(data:Validate,request:Request,db=Depends(get_db)):
 limiter.check(request,'worker-invitation-validate',limit=20);i=find_invite(db,data.invitation,data.contact);view=invitation_view(db,i);view['contact']=masked(i.contact)
 return {**view,'delivery_available':resident_delivery.capabilities()['email' if i.contact_kind=='email' else 'sms'],'manager_approval_required':True}
@router.post('/worker/auth/invitations/challenge',status_code=201)
def challenge(data:Validate,request:Request,db=Depends(get_db)):
 limiter.check(request,'worker-contact-send',normal_contact(data.contact)[1],limit=3,seconds=600);limiter.check(request,'worker-contact-send-ip',limit=10,seconds=600);i=find_invite(db,data.invitation,data.contact)
 id=uid('WC-');code=str(secrets.randbelow(90000000)+10000000);resident_delivery.send_code(i.contact,i.contact_kind,code,'worker invitation')
 db.add(ContactChallenge(id=id,purpose='worker_invitation',contact=i.contact,worker_invitation_id=i.id,code_hash=token_hash(id+'|'+code),expires_at=(datetime.now(timezone.utc)+timedelta(minutes=10)).isoformat()));audit(db,i.property_id,None,'worker.contact_challenge_sent',i.id)
 return {'challenge_id':id,'message':'Verification code sent to '+masked(i.contact)}
@router.post('/worker/auth/invitations/redeem',status_code=201)
def redeem(data:Redeem,request:Request,db=Depends(get_db)):
 limiter.check(request,'worker-invitation-redeem',limit=10);limiter.check(request,'worker-invitation-code',data.invitation,limit=5,seconds=600);i=find_invite(db,data.invitation,data.contact);t=db.get(Technician,i.technician_id);method=None;ch=None
 if len(data.full_name.strip())<2:raise HTTPException(422,'Enter your full name')
 if data.challenge_id:
  ch=db.get(ContactChallenge,data.challenge_id)
  if not ch or ch.purpose!='worker_invitation' or ch.worker_invitation_id!=i.id or ch.contact!=i.contact or ch.used_at or ch.expires_at<=now() or not secrets.compare_digest(ch.code_hash,token_hash(ch.id+'|'+(data.verification_code or ''))):raise HTTPException(422,'Verification code is invalid or expired')
  method='email_code' if i.contact_kind=='email' else 'sms_code'
 elif resident_delivery.capabilities()['email' if i.contact_kind=='email' else 'sms']:raise HTTPException(422,'Verify the registered contact before completing setup')
 u=contact_user(db,i.contact_kind,i.contact)
 if u and (u.role!='worker' or not u.active or not verify_password(data.password,u.password_hash)):raise HTTPException(409,'This contact already has an account. Use its existing password or account recovery.')
 if t.user_id and (not u or t.user_id!=u.id):raise HTTPException(409,'This technician is already linked to another account')
 if u:
  other=db.scalar(select(Technician).where(Technician.user_id==u.id,Technician.id!=t.id))
  if other:raise HTTPException(409,'This account already belongs to a different technician record')
 m=db.scalar(select(Membership).where(Membership.user_id==u.id,Membership.property_id==i.property_id)) if u else None
 if m and (m.state in ['pending_contact','pending_approval'] or m.state=='active' and (not m.expires_at or m.expires_at>now())):raise HTTPException(409,'A worker membership already exists. Sign in to follow its status.')
 changed=db.execute(update(WorkerInvitation).where(WorkerInvitation.id==i.id,WorkerInvitation.state=='pending',WorkerInvitation.expires_at>now(),WorkerInvitation.redeemed_at==None,WorkerInvitation.redeemed_by==None,WorkerInvitation.token_hash==i.token_hash,WorkerInvitation.pairing_hash==i.pairing_hash).values(state='redeemed',redeemed_at=now()))
 if changed.rowcount!=1:raise HTTPException(409,'This invitation was used or changed')
 if not db.get(Role,'worker'):db.add(Role(id='worker',name='Worker'));db.flush()
 if not u:u=User(id=uid('WORKER-'),name=data.full_name.strip(),email=i.contact if i.contact_kind=='email' else None,mobile=i.contact if i.contact_kind=='mobile' else None,password_hash=hash_password(data.password),role='worker',preferences={});db.add(u);db.flush()
 if not m:m=Membership(property_id=i.property_id,user_id=u.id);db.add(m)
 m.access_policy='approval_required';m.unit_id=None;m.membership_type=t.employment_type;m.state='pending_approval' if method else 'pending_contact';m.expires_at=i.employment_expires_at;m.contact_verified_at=now() if method else None;m.contact_method=method;m.approved_at=None;m.approved_by=None;m.rejection_reason=None;t.user_id=u.id;i.redeemed_by=u.id
 if ch:
  changed=db.execute(update(ContactChallenge).where(ContactChallenge.id==ch.id,ContactChallenge.used_at==None,ContactChallenge.expires_at>now()).values(used_at=now(),verified_at=now()))
  if changed.rowcount!=1:raise HTTPException(409,'Verification code was used or expired')
 db.flush();audit(db,i.property_id,u.id,'worker.membership_requested',t.id,{'invitation_id':i.id,'state':m.state});return {'membership_id':m.id,'state':m.state,'approval_required':True,'message':'Sign in to follow your approval request. Property access requires manager approval.'}
@router.get('/worker/onboarding')
def onboarding(user=Depends(current_user),db=Depends(get_db)):
 if user.role!='worker':raise HTTPException(403,'Worker account required')
 return {'workers':[technician_view(db,t) for t in db.scalars(select(Technician).where(Technician.user_id==user.id))],'has_approved_membership':bool(properties(db,user)),'delivery':resident_delivery.capabilities()}
@router.get('/worker/auth/options')
def options():return {'delivery':resident_delivery.capabilities(),'approval_required':True,'minimum_password_length':12}
@router.post('/worker/auth/recovery',status_code=202)
def recovery(data:Recover,request:Request,db=Depends(get_db)):
 kind,contact=normal_contact(data.contact);limiter.check(request,'worker-recovery-contact',contact,limit=3,seconds=600);limiter.check(request,'worker-recovery-ip',limit=10,seconds=600);available=resident_delivery.capabilities()['email' if kind=='email' else 'sms'];u=contact_user(db,kind,contact);id=uid('WR-')
 if u and u.role=='worker' and u.active and available:
  code=str(secrets.randbelow(90000000)+10000000);resident_delivery.send_code(contact,kind,code,'worker recovery');db.add(ContactChallenge(id=id,purpose='worker_recovery',contact=contact,user_id=u.id,code_hash=token_hash(id+'|'+code),expires_at=(datetime.now(timezone.utc)+timedelta(minutes=10)).isoformat()))
 return {'challenge_id':id,'delivery_available':available,'message':'If a matching account can receive verification messages, a code has been sent. Otherwise contact property management.'}
@router.post('/worker/auth/recovery/complete')
def recover_complete(data:Reset,request:Request,db=Depends(get_db)):
 limiter.check(request,'worker-recovery-verify',data.challenge_id,limit=5,seconds=600);kind,contact=normal_contact(data.contact);ch=db.get(ContactChallenge,data.challenge_id)
 if data.password!=data.confirm_password:raise HTTPException(422,'Passwords do not match')
 if not ch or ch.purpose!='worker_recovery' or ch.contact!=contact or ch.used_at or ch.expires_at<=now() or not secrets.compare_digest(ch.code_hash,token_hash(ch.id+'|'+data.code)):raise HTTPException(422,'Recovery code is invalid or expired')
 u=db.get(User,ch.user_id)
 if not u or u.role!='worker' or not u.active or getattr(u,kind)!=contact:raise HTTPException(422,'Recovery code is invalid or expired')
 changed=db.execute(update(ContactChallenge).where(ContactChallenge.id==ch.id,ContactChallenge.used_at==None,ContactChallenge.expires_at>now()).values(used_at=now(),verified_at=now()))
 if changed.rowcount!=1:raise HTTPException(409,'This recovery code was already used')
 u.password_hash=hash_password(data.password);db.execute(delete(Session).where(Session.user_id==u.id))
 for m in db.scalars(select(Membership).where(Membership.user_id==u.id)):audit(db,m.property_id,u.id,'worker.account_recovered',u.id)
 return {'ok':True,'message':'Password updated. Sign in again.'}

class WorkerProfile(Input):
 full_name:str=Field(min_length=2,max_length=100)
 employee_id:str|None=Field(default=None,max_length=80)
 department:str=Field(min_length=2,max_length=100)
 specialisation:str=Field(min_length=2,max_length=160)
 employment_type:Literal['employee','contractor','agency','temporary','other']
 employment_expires_at:AwareDatetime|None=None
 availability:Literal['available','busy','on_break','off_duty']
@router.patch('/manager/workers/{id}/profile')
def manager_profile(id:str,data:WorkerProfile,user=Depends(manager),db=Depends(get_db)):
 from .worker_services import working,refresh_available
 t=record(db,Technician,id,user)
 employee=(data.employee_id or '').strip() or None
 if not data.full_name.strip() or (t.user_id and not employee):raise HTTPException(422,'Enter a name and worker employee ID')
 if data.availability=='available' and working(db,t.id):raise HTTPException(409,'Active assigned work prevents available status')
 duplicate=db.scalar(select(Technician.id).where(Technician.property_id==t.property_id,Technician.employee_id==employee,Technician.id!=t.id))
 if employee and duplicate:raise HTTPException(409,'Employee ID already belongs to another technician')
 expiry=utc(data.employment_expires_at)
 if expiry and expiry<=now():raise HTTPException(422,'Choose a future employment expiry or suspend access')
 t.name=data.full_name.strip();t.employee_id=employee;t.department=data.department.strip();t.specialisation=data.specialisation.strip();t.employment_type=data.employment_type;t.employment_expires_at=expiry;t.availability=data.availability
 if t.user_id:
  u=db.get(User,t.user_id);u.name=t.name;m=db.scalar(select(Membership).where(Membership.user_id==u.id,Membership.property_id==t.property_id))
  if m:
   if m.state=='active' and m.expires_at and m.expires_at<=now():m.state='inactive';db.execute(delete(Session).where(Session.user_id==u.id))
   m.membership_type=t.employment_type;m.expires_at=expiry
 refresh_available(db,t);audit(db,t.property_id,user.id,'worker.profile_managed',t.id,{'fields':list(data.model_fields_set)});db.flush();return technician_view(db,t)
