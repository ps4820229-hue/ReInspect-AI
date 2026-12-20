"""Invitation and membership approvals. Tokens stay hashed; no automatic access."""
import base64,io,json,re,secrets,time,threading
from collections import OrderedDict,deque
from datetime import datetime,timezone,timedelta
from typing import Literal
from types import SimpleNamespace
import qrcode
from fastapi import APIRouter,Depends,HTTPException,Request
from pydantic import BaseModel,ConfigDict,Field,AwareDatetime,model_validator
from sqlalchemy import select,update,delete,or_
from .db import get_db,now,uid
from .models import (User,Property,Building,Floor,Unit,Membership,ResidentInvitation,ContactChallenge,
                     Session,AuditLog,ResidentMessage,PropertyAnnouncement)
from .security import membership_state,membership_access,manager,current_user,properties,scope,record,token_hash,hash_password,verify_password
from .services import dump,audit
from . import resident_delivery
router=APIRouter(prefix='/api/v1')
class Input(BaseModel):model_config=ConfigDict(extra='forbid',allow_inf_nan=False)

def utc(value):return value.astimezone(timezone.utc).isoformat() if value else None

def normal_contact(contact):
 contact=contact.strip()
 if '@' in contact:
  if not re.fullmatch(r'[^\s@]{1,120}@[^\s@.]+(?:\.[^\s@.]+)+',contact) or len(contact)>200:raise HTTPException(422,'Enter a valid email address')
  return 'email',contact.lower()
 contact=re.sub(r'[\s()-]','',contact)
 if not re.fullmatch(r'\+[1-9][0-9]{7,14}',contact):raise HTTPException(422,'Enter a mobile number with country code, for example +91 followed by the mobile number')
 return 'mobile',contact

def contact_user(db,kind,contact):
 return db.scalar(select(User).where(User.email==contact if kind=='email' else User.mobile==contact))

def masked(value):
 if '@' in value:
  a,b=value.split('@',1);return a[:1]+'•••@'+b
 return value[:3]+'••••'+value[-3:]

class RateLimit:
 """Bounded process-local limiter, matching the supported single-worker service."""
 def __init__(self):self.values=OrderedDict();self.lock=threading.Lock()
 def check(self,request,operation,subject='',limit=12,seconds=60):
  ip=request.client.host if request.client else 'local';key=(operation,ip,token_hash(subject));stamp=time.monotonic()
  with self.lock:
   while len(self.values)>4096:self.values.popitem(last=False)
   q=self.values.setdefault(key,deque());self.values.move_to_end(key)
   while q and q[0]<=stamp-seconds:q.popleft()
   if len(q)>=limit:raise HTTPException(429,'Too many attempts. Wait before trying again.')
   q.append(stamp)
limiter=RateLimit()

def invitation_state(i):
 return 'expired' if i.state=='pending' and i.expires_at<=now() else i.state

def unit_info(db,unit_id):
 u=db.get(Unit,unit_id);f=db.get(Floor,u.floor_id);b=db.get(Building,f.building_id);p=db.get(Property,u.property_id)
 return {'property_id':p.id,'property_name':p.name,'building_id':b.id,'building':b.name,'floor_id':f.id,'floor':f.name,'unit_id':u.id,'unit':u.name}

def invitation_public(db,i):
 return {'id':i.id,**unit_info(db,i.unit_id),'full_name':i.full_name,'contact':i.contact,'contact_kind':i.contact_kind,'membership_type':i.membership_type,'tenancy_expires_at':i.tenancy_expires_at,'expires_at':i.expires_at,'state':invitation_state(i),'created_at':i.created_at,'redeemed_at':i.redeemed_at}

def membership_public(db,m):
 u=db.get(User,m.user_id);p=db.get(Property,m.property_id)
 state=membership_state(m,u.role)
 from .ecosystem_api import assigned_unit
 valid_unit=assigned_unit(db,m)
 return {'id':m.id,'user_id':u.id,'name':u.name,'email':u.email,'mobile':u.mobile,'property_id':p.id,'property_name':p.name,
         **(unit_info(db,valid_unit.id) if valid_unit else {'unit_id':None,'unit':None,'building':None,'floor':None}),
         'unit_assignment_required':u.role=='resident' and not valid_unit,'private_requests_allowed':u.role=='resident' and bool(valid_unit) and membership_access(m,u.role),
         'state':state,'access_policy':m.access_policy,'access_granted':membership_access(m,u.role),'membership_type':m.membership_type,'expires_at':m.expires_at,'created_at':m.created_at,
         'approved_at':m.approved_at,'contact_verified_at':m.contact_verified_at,'contact_method':m.contact_method,'rejection_reason':m.rejection_reason}

def find_invitation(db,value,contact):
 if len(value)>200:raise HTTPException(422,'Invalid invitation')
 key=token_hash(value.strip());pair=token_hash(re.sub(r'[\s-]','',value).upper())
 i=db.scalar(select(ResidentInvitation).where(or_(ResidentInvitation.token_hash==key,ResidentInvitation.pairing_hash==pair)))
 if not i:raise HTTPException(404,'Invalid invitation or contact details')
 kind,normal=normal_contact(contact)
 if not secrets.compare_digest(i.contact.encode('utf-8'),normal.encode('utf-8')):raise HTTPException(404,'Invalid invitation or contact details')
 state=invitation_state(i)
 if state!='pending':raise HTTPException(410 if state in ['expired','revoked'] else 409,{'code':'invitation_'+state,'message':{'expired':'This invitation has expired. Ask your manager for a new one.','revoked':'This invitation was revoked. Contact property management.','redeemed':'This invitation has already been used. Sign in or ask your manager for help.'}.get(state,'Invitation is unavailable')})
 if i.tenancy_expires_at and i.tenancy_expires_at<=now():raise HTTPException(410,'The tenancy period has expired')
 return i

def make_secrets(i,request,application="resident"):
 raw=secrets.token_urlsafe(32);pair=''.join(secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZ23456789') for _ in range(12))
 i.token_hash=token_hash(raw);i.pairing_hash=token_hash(pair)
 link=str(request.base_url).rstrip('/')+'/'+application+'/join#invite='+raw
 qr=qrcode.make(link);out=io.BytesIO();qr.save(out,format='PNG')
 return {'pairing_code':'-'.join(pair[x:x+4] for x in range(0,12,4)),'invitation_link':link,'qr_data_url':'data:image/png;base64,'+base64.b64encode(out.getvalue()).decode()}

class Invite(Input):
 property_id:str;unit_id:str
 full_name:str=Field(min_length=2,max_length=100)
 contact:str=Field(min_length=5,max_length=200)
 membership_type:Literal['tenant','owner','family','other']='tenant'
 tenancy_expires_at:AwareDatetime|None=None
 expires_in_hours:int|None=Field(default=None,ge=1,le=168,strict=True)
@router.post('/manager/resident-invitations',status_code=201)
def create_invite(data:Invite,request:Request,user=Depends(manager),db=Depends(get_db)):
 scope(db,user,data.property_id);unit=record(db,Unit,data.unit_id,user)
 if unit.property_id!=data.property_id:raise HTTPException(422,'Apartment property mismatch')
 kind,contact=normal_contact(data.contact);expiry=utc(data.tenancy_expires_at)
 if expiry and expiry<=now():raise HTTPException(422,'Tenancy expiry must be in the future')
 existing=contact_user(db,kind,contact)
 if existing and existing.role!='resident':raise HTTPException(409,'This contact belongs to a different account role')
 # Serialize issuance in the property, so concurrent requests cannot both pass
 # the pending-invitation check (also effective on SQLite's single writer).
 db.execute(update(Property).where(Property.id==data.property_id).values(name=Property.name))
 if db.scalar(select(ResidentInvitation.id).where(ResidentInvitation.property_id==data.property_id,ResidentInvitation.contact==contact,ResidentInvitation.state=='pending',ResidentInvitation.expires_at>now())):raise HTTPException(409,'A current invitation already exists; revoke or regenerate it first')
 p=db.get(Property,data.property_id);hours=data.expires_in_hours or int((p.settings or {}).get('invitation_expiry_hours',24));hours=max(1,min(168,hours))
 i=ResidentInvitation(property_id=data.property_id,unit_id=unit.id,full_name=data.full_name.strip(),contact_kind=kind,contact=contact,membership_type=data.membership_type,tenancy_expires_at=expiry,expires_at=(datetime.now(timezone.utc)+timedelta(hours=hours)).isoformat(),created_by=user.id,state='pending')
 secrets_once=make_secrets(i,request);db.add(i);db.flush();audit(db,i.property_id,user.id,'invitation.created',i.id,{'unit_id':unit.id,'expires_at':i.expires_at,'contact_kind':kind})
 return {**invitation_public(db,i),**secrets_once,'delivery_sent':False,'notice':'Share securely with the intended resident. The link and pairing code are shown once. Contact verification and manager approval are still required.'}

class Reason(Input):reason:str=Field(min_length=3,max_length=1000)
@router.post('/manager/resident-invitations/{id}/revoke')
def revoke_invite(id:str,data:Reason,user=Depends(manager),db=Depends(get_db)):
 i=record(db,ResidentInvitation,id,user)
 if i.state=='revoked':return {'ok':True}
 db.execute(update(ResidentInvitation).where(ResidentInvitation.id==i.id).values(state='revoked',revoked_at=now()))
 # A concurrent redemption may have completed while this writer waited.
 db.refresh(i)
 if i.redeemed_by:
  m=db.scalar(select(Membership).where(Membership.user_id==i.redeemed_by,Membership.property_id==i.property_id))
  if m and m.state in ['pending_contact','pending_approval']:
   m.state='revoked';m.rejection_reason=data.reason;db.execute(delete(Session).where(Session.user_id==m.user_id))
 audit(db,i.property_id,user.id,'invitation.revoked',i.id,{'reason':data.reason});return {'ok':True}

@router.post('/manager/resident-invitations/{id}/regenerate')
def regenerate(id:str,request:Request,user=Depends(manager),db=Depends(get_db)):
 i=record(db,ResidentInvitation,id,user)
 if i.state=='redeemed' or i.redeemed_at or i.redeemed_by:raise HTTPException(409,'Used invitations cannot be regenerated. Manage the submitted membership instead.')
 p=db.get(Property,i.property_id);hours=max(1,min(168,int((p.settings or {}).get('invitation_expiry_hours',24))))
 holder=SimpleNamespace();secret=make_secrets(holder,request)
 changed=db.execute(update(ResidentInvitation).where(ResidentInvitation.id==i.id,ResidentInvitation.redeemed_at==None,ResidentInvitation.redeemed_by==None,ResidentInvitation.state==i.state,ResidentInvitation.token_hash==i.token_hash,ResidentInvitation.pairing_hash==i.pairing_hash).values(state='pending',revoked_at=None,expires_at=(datetime.now(timezone.utc)+timedelta(hours=hours)).isoformat(),token_hash=holder.token_hash,pairing_hash=holder.pairing_hash))
 if changed.rowcount!=1:raise HTTPException(409,'This invitation was used or changed. Refresh before trying again.')
 db.execute(update(ContactChallenge).where(ContactChallenge.invitation_id==i.id,ContactChallenge.used_at==None).values(used_at=now()))
 db.refresh(i)
 audit(db,i.property_id,user.id,'invitation.regenerated',i.id,{'expires_at':i.expires_at});return {**invitation_public(db,i),**secret,'delivery_sent':False}

@router.get('/manager/resident-access')
def access_list(property_id:str,user=Depends(manager),db=Depends(get_db)):
 scope(db,user,property_id)
 return {'memberships':[membership_public(db,m) for m in db.scalars(select(Membership).join(User,User.id==Membership.user_id).where(Membership.property_id==property_id,User.role=='resident').order_by(Membership.created_at.desc()))],
         'invitations':[invitation_public(db,i) for i in db.scalars(select(ResidentInvitation).where(ResidentInvitation.property_id==property_id).order_by(ResidentInvitation.created_at.desc()))],
         'activity':[dump(a) for a in db.scalars(select(AuditLog).where(AuditLog.property_id==property_id,or_(AuditLog.action.like('membership.%'),AuditLog.action.like('invitation.%'))).order_by(AuditLog.created_at.desc()).limit(200))],
         'delivery':resident_delivery.capabilities(),'default_expiry_hours':int((db.get(Property,property_id).settings or {}).get('invitation_expiry_hours',24))}

class Decision(Reason):action:Literal['verify_contact','approve','reject','deactivate','reactivate']
@router.post('/manager/resident-memberships/{id}/decision')
def membership_decision(id:str,data:Decision,user=Depends(manager),db=Depends(get_db)):
 m=record(db,Membership,id,user);u=db.get(User,m.user_id)
 if u.role!='resident':raise HTTPException(403,'This workflow manages resident memberships only')
 if data.action=='verify_contact':
  if not u.email and not u.mobile:raise HTTPException(409,'Record the intended contact before independent verification')
  if m.state not in ['pending_contact','pending_approval','active','inactive']:raise HTTPException(409,'Contact verification is not available in this state')
  m.contact_verified_at=now();m.contact_method='manager_verified'
  if m.state=='pending_contact':m.state='pending_approval'
 elif data.action in ['approve','reactivate']:
  if m.state not in (['pending_approval'] if data.action=='approve' else ['inactive']):raise HTTPException(409,'Membership is not awaiting this action')
  if not m.contact_verified_at:raise HTTPException(409,'Independently verify the intended resident contact before approving access')
  if m.expires_at and m.expires_at<=now():raise HTTPException(409,'The tenancy has expired; issue a new invitation with approved tenancy details')
  m.state='active';m.access_policy='approval_required';m.approved_at=now();m.approved_by=user.id;m.rejection_reason=None
 elif data.action=='reject':
  if m.state not in ['pending_contact','pending_approval']:raise HTTPException(409,'Only pending membership requests can be rejected')
  m.state='rejected';m.rejection_reason=data.reason
 else:
  if m.state!='active':raise HTTPException(409,'Only active memberships can be deactivated')
  m.state='inactive';m.rejection_reason=data.reason
 if data.action in ['reject','deactivate']:db.execute(delete(Session).where(Session.user_id==u.id))
 audit(db,m.property_id,user.id,'membership.'+data.action,m.id,{'reason':data.reason,'user_id':m.user_id,'state':m.state,'contact_method':m.contact_method});db.flush()
 return membership_public(db,m)

class Validate(Input):
 invitation:str=Field(min_length=6,max_length=200)
 contact:str=Field(min_length=5,max_length=200)
@router.post('/resident/auth/invitations/validate')
def validate(data:Validate,request:Request,db=Depends(get_db)):
 limiter.check(request,'invitation-validation',limit=20);i=find_invitation(db,data.invitation,data.contact)
 return {**unit_info(db,i.unit_id),'invitation_id':i.id,'full_name':i.full_name,'contact':masked(i.contact),'contact_kind':i.contact_kind,'membership_type':i.membership_type,'expires_at':i.expires_at,'tenancy_expires_at':i.tenancy_expires_at,'delivery_available':resident_delivery.capabilities()['email' if i.contact_kind=='email' else 'sms'],'manager_approval_required':True}

@router.get('/resident/auth/options')
def auth_options():return {'delivery':resident_delivery.capabilities(),'approval_required':True,'minimum_password_length':12}

@router.post('/resident/auth/invitations/challenge',status_code=201)
def challenge(data:Validate,request:Request,db=Depends(get_db)):
 limiter.check(request,'contact-send',normal_contact(data.contact)[1],limit=3,seconds=600);limiter.check(request,'contact-send-ip',limit=10,seconds=600);i=find_invitation(db,data.invitation,data.contact)
 code=str(secrets.randbelow(90000000)+10000000);id=uid('CC-')
 resident_delivery.send_code(i.contact,'email' if i.contact_kind=='email' else 'mobile',code,'invitation')
 ch=ContactChallenge(id=id,purpose='invitation',contact=i.contact,invitation_id=i.id,code_hash=token_hash(id+'|'+code),expires_at=(datetime.now(timezone.utc)+timedelta(minutes=10)).isoformat());db.add(ch)
 audit(db,i.property_id,None,'invitation.contact_challenge_sent',i.id,{'channel':i.contact_kind})
 return {'challenge_id':id,'expires_at':ch.expires_at,'message':'Verification code sent to '+masked(i.contact)}

class Redeem(Validate):
 full_name:str=Field(min_length=2,max_length=100)
 password:str=Field(min_length=12,max_length=200)
 confirm_password:str=Field(min_length=12,max_length=200)
 challenge_id:str|None=None
 verification_code:str|None=Field(default=None,max_length=12)
 @model_validator(mode='after')
 def matches(self):
  if self.password!=self.confirm_password:raise ValueError('Password confirmation does not match')
  return self
@router.post('/resident/auth/invitations/redeem',status_code=201)
def redeem(data:Redeem,request:Request,db=Depends(get_db)):
 limiter.check(request,'invitation-redeem',limit=10);limiter.check(request,'invitation-code',data.invitation,limit=5,seconds=600);i=find_invitation(db,data.invitation,data.contact)
 method=None;ch=None;provider=resident_delivery.capabilities()['email' if i.contact_kind=='email' else 'sms']
 if data.challenge_id:
  ch=db.get(ContactChallenge,data.challenge_id)
  if not ch or ch.invitation_id!=i.id or ch.purpose!='invitation' or ch.contact!=i.contact or ch.used_at or ch.expires_at<=now() or not secrets.compare_digest(ch.code_hash,token_hash(ch.id+'|'+(data.verification_code or ''))):raise HTTPException(422,'Verification code is invalid or expired')
  method='email_code' if i.contact_kind=='email' else 'sms_code'
 elif provider:raise HTTPException(422,'Verify the intended contact using the delivered code before completing setup')
 u=contact_user(db,i.contact_kind,i.contact)
 if u and (u.role!='resident' or not u.active or not verify_password(data.password,u.password_hash)):raise HTTPException(409,'This contact already has an account. Sign in with its existing password or use account recovery.')
 m=db.scalar(select(Membership).where(Membership.user_id==u.id,Membership.property_id==i.property_id)) if u else None
 if m and (m.state in ['pending_contact','pending_approval'] or m.state=='active' and (not m.expires_at or m.expires_at>now())):raise HTTPException(409,'A membership already exists. Sign in to view its status.')
 token_before=i.token_hash;pair_before=i.pairing_hash
 changed=db.execute(update(ResidentInvitation).where(ResidentInvitation.id==i.id,ResidentInvitation.state=='pending',ResidentInvitation.redeemed_at==None,ResidentInvitation.redeemed_by==None,ResidentInvitation.expires_at>now(),ResidentInvitation.token_hash==token_before,ResidentInvitation.pairing_hash==pair_before).values(state='redeemed',redeemed_at=now()))
 if changed.rowcount!=1:raise HTTPException(409,'This invitation has already been used or changed')
 if not u:
  u=User(name=data.full_name.strip(),email=i.contact if i.contact_kind=='email' else None,mobile=i.contact if i.contact_kind=='mobile' else None,role='resident',password_hash=hash_password(data.password),preferences={});db.add(u);db.flush()
 if not m:m=Membership(property_id=i.property_id,user_id=u.id);db.add(m)
 m.access_policy='approval_required';m.unit_id=i.unit_id;m.membership_type=i.membership_type;m.expires_at=i.tenancy_expires_at;m.state='pending_approval' if method else 'pending_contact';m.contact_verified_at=now() if method else None;m.contact_method=method;m.rejection_reason=None;m.approved_at=None;m.approved_by=None
 i.redeemed_by=u.id
 if ch:
  used=db.execute(update(ContactChallenge).where(ContactChallenge.id==ch.id,ContactChallenge.used_at==None,ContactChallenge.expires_at>now()).values(used_at=now(),verified_at=now()))
  if used.rowcount!=1:raise HTTPException(409,'This verification code was used or expired. Request another code.')
 db.flush();audit(db,i.property_id,u.id,'membership.requested',m.id,{'invitation_id':i.id,'unit_id':i.unit_id,'contact_method':method,'state':m.state})
 return {'membership_id':m.id,'state':m.state,'contact_verified':bool(method),'approval_required':True,'message':'Sign in to follow your approval request. Property access remains disabled until manager approval.'}

@router.get('/resident/onboarding')
def onboarding(user=Depends(current_user),db=Depends(get_db)):
 if user.role!='resident':raise HTTPException(403,'Resident account required')
 return {'memberships':[membership_public(db,m) for m in db.scalars(select(Membership).where(Membership.user_id==user.id))],'has_approved_membership':bool(properties(db,user)),'delivery':resident_delivery.capabilities()}

class Recover(Input):contact:str=Field(min_length=5,max_length=200)
@router.post('/resident/auth/recovery',status_code=202)
def recovery(data:Recover,request:Request,db=Depends(get_db)):
 limiter.check(request,'recovery-contact',normal_contact(data.contact)[1],limit=3,seconds=600);limiter.check(request,'recovery-ip',limit=10,seconds=600)
 kind,contact=normal_contact(data.contact);available=resident_delivery.capabilities()['email' if kind=='email' else 'sms'];u=contact_user(db,kind,contact)
 id=uid('RC-')
 if u and u.role=='resident' and u.active and available:
  code=str(secrets.randbelow(90000000)+10000000);resident_delivery.send_code(contact,kind,code,'recovery')
  db.add(ContactChallenge(id=id,purpose='recovery',user_id=u.id,contact=contact,code_hash=token_hash(id+'|'+code),expires_at=(datetime.now(timezone.utc)+timedelta(minutes=10)).isoformat()))
 return {'challenge_id':id,'delivery_available':available,'message':'If a matching account can receive verification messages, a code has been sent. If delivery is unavailable, contact your property manager.'}
class Reset(Recover):
 challenge_id:str
 code:str=Field(min_length=6,max_length=12)
 password:str=Field(min_length=12,max_length=200)
 confirm_password:str=Field(min_length=12,max_length=200)
@router.post('/resident/auth/recovery/complete')
def recover_complete(data:Reset,request:Request,db=Depends(get_db)):
 limiter.check(request,'recovery-verify',data.challenge_id,limit=5,seconds=600);kind,contact=normal_contact(data.contact);ch=db.get(ContactChallenge,data.challenge_id)
 if data.password!=data.confirm_password:raise HTTPException(422,'Password confirmation does not match')
 if not ch or ch.purpose!='recovery' or ch.contact!=contact or ch.used_at or ch.expires_at<=now() or not secrets.compare_digest(ch.code_hash,token_hash(ch.id+'|'+data.code)):raise HTTPException(422,'Recovery code is invalid or expired')
 u=db.get(User,ch.user_id)
 if not u or u.role!='resident' or not u.active or getattr(u,kind)!=contact:raise HTTPException(422,'Recovery code is invalid or expired')
 changed=db.execute(update(ContactChallenge).where(ContactChallenge.id==ch.id,ContactChallenge.used_at==None,ContactChallenge.expires_at>now()).values(used_at=now(),verified_at=now()))
 if changed.rowcount!=1:raise HTTPException(409,'This recovery code has already been used')
 u.password_hash=hash_password(data.password);db.execute(delete(Session).where(Session.user_id==u.id))
 for m in db.scalars(select(Membership).where(Membership.user_id==u.id)):audit(db,m.property_id,u.id,'account.recovered',u.id)
 return {'ok':True,'message':'Password updated. Sign in again.'}

class AccountContact(Input):
 contact:str=Field(min_length=5,max_length=200)
 reason:str=Field(min_length=10,max_length=1000)

@router.put('/manager/accounts/{id}/contact')
def correct_account_contact(id:str,data:AccountContact,user=Depends(manager),db=Depends(get_db)):
 """Correct a real contact; changing it invalidates contact and approval proofs."""
 u=db.get(User,id)
 members=list(db.scalars(select(Membership).where(Membership.user_id==id))) if u else []
 managed=set(properties(db,user));owned={m.property_id for m in members}
 if not u or not owned.intersection(managed):raise HTTPException(404,'Account not found')
 if u.role not in ['resident','worker']:raise HTTPException(403,'Use resident or worker account management')
 if not owned.issubset(managed):raise HTTPException(409,'This account spans other properties; central access administration is required')
 if len(data.reason.strip())<10:raise HTTPException(422,'Record why the intended contact is being changed')
 kind,contact=normal_contact(data.contact);existing=contact_user(db,kind,contact)
 if (existing and existing.id!=u.id) or db.scalar(select(User.id).where(User.id!=u.id,User.username==contact)):raise HTTPException(409,'Contact already belongs to another account')
 if getattr(u,kind)==contact:return {'ok':True,'changed':False,'verification_required':any(not m.contact_verified_at for m in members)}
 previous=getattr(u,kind);setattr(u,kind,contact)
 for m in members:
  m.contact_verified_at=None;m.contact_method=None;m.approved_at=None;m.approved_by=None;m.access_policy='approval_required'
  if m.state in ['active','pending_contact','pending_approval']:m.state='pending_contact'
  audit(db,m.property_id,user.id,'account.contact_corrected',u.id,{'contact_kind':kind,'previous_contact':masked(previous) if previous else None,'contact':masked(contact),'reason':data.reason.strip(),'verification_and_approval_required':True})
 db.execute(delete(Session).where(Session.user_id==u.id))
 db.execute(update(ContactChallenge).where(ContactChallenge.user_id==u.id,ContactChallenge.used_at==None).values(used_at=now()))
 db.flush()
 return {'ok':True,'changed':True,'verification_required':True,'approval_required':True,'sessions_revoked':True,'memberships':[membership_public(db,m) for m in members]}
