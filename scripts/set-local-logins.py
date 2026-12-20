#!/usr/bin/env python3
"""Set role-named accounts in the explicitly selected local workspace.

Run after migration with REINSPECT_RUNTIME / DATABASE_URL set. The password is
read from stdin, never embedded in application source or a startup default.
Existing contacts, records, memberships and role permissions are preserved.
"""
import json,os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from sqlalchemy import select,delete
from app.db import SessionLocal,RUNTIME,DATABASE_URL,now,uid
from app.models import User,Membership,Technician,Session,Role
from app.security import hash_password
from app.services import audit

if not os.environ.get('REINSPECT_RUNTIME'):
 raise SystemExit('Select the local workspace explicitly using REINSPECT_RUNTIME.')
if DATABASE_URL!='sqlite:///'+str(RUNTIME/'reinspect.db'):
 raise SystemExit('This command only configures the selected local workspace SQLite database.')
password=sys.stdin.readline().rstrip('\r\n')
if not password or len(password)>200:raise SystemExit('Provide a password on stdin (1–200 characters).')
aliases={}
with SessionLocal() as db:
 managers=list(db.scalars(select(User).where(User.role=='manager',User.active==True).order_by(User.created_at,User.id)))
 if not managers:raise SystemExit('An existing active manager is required.')
 manager=next((u for u in managers if u.id=='manager'),managers[0])
 member=db.scalar(select(Membership).where(Membership.user_id==manager.id,Membership.state=='active').order_by(Membership.created_at))
 if not member:raise SystemExit('An active manager property membership is required.')
 for role in ['resident','worker']:
  if not db.get(Role,role):db.add(Role(id=role,name=role.capitalize()))
 db.flush()
 for role in ['resident','worker']:
  existing=db.scalar(select(User).join(Membership,Membership.user_id==User.id).where(User.role==role,Membership.property_id==member.property_id,User.active==True))
  if existing:continue
  tech=db.scalar(select(Technician).where(Technician.property_id==member.property_id,Technician.user_id==None).order_by(Technician.created_at,Technician.id)) if role=='worker' else None
  user=User(id=uid(role.upper()+'-'),name=tech.name if tech else role.capitalize(),role=role,password_hash=hash_password(password),active=True)
  db.add(user);db.flush()
  db.add(Membership(property_id=member.property_id,user_id=user.id,state='pending_contact',membership_type='employee' if role=='worker' else 'tenant',approved_by=manager.id,approved_at=now()))
  if role=='worker':
   if tech:tech.user_id=user.id
   else:
    tech=Technician(id=uid('TECH-'),property_id=member.property_id,user_id=user.id,name=user.name,department='Maintenance',specialisation='General maintenance',availability='available',available=True)
    db.add(tech)
   if not tech.employee_id:tech.employee_id='WORKER-'+tech.id[-8:].upper()
  audit(db,member.property_id,manager.id,'account.local_access_created',user.id,{'role':role,'source':'explicit_local_configuration'})
 db.flush()
 users=list(db.scalars(select(User).where(User.role.in_(['manager','resident','worker']))))
 for user in users:user.username=None
 db.flush()
 for role in ['manager','resident','worker']:
  group=sorted((u for u in users if u.role==role),key=lambda u:(u.id!=role,not u.active,u.created_at,u.id))
  for index,user in enumerate(group,1):
   alias=role+(str(index) if index>1 else '')
   collision=db.scalar(select(User.id).where(User.id!=user.id,((User.email==alias)|(User.mobile==alias))))
   if collision:raise RuntimeError('Username conflicts with another account contact: '+alias)
   user.username=alias;user.password_hash=hash_password(password)
   db.execute(delete(Session).where(Session.user_id==user.id))
   aliases[alias]={'username':alias,'email':user.email,'password':password,'role':role}
   for m in db.scalars(select(Membership).where(Membership.user_id==user.id)):
    audit(db,m.property_id,manager.id,'account.local_signin_configured',user.id,{'username':alias,'password_changed':True})
 db.commit()
path=RUNTIME/'credentials.json'
credentials=json.loads(path.read_text()) if path.exists() else {}
credentials.update(aliases)
path.write_text(json.dumps(credentials,indent=2)+'\n');path.chmod(0o600)
print(json.dumps({'configured_usernames':list(aliases),'sessions_revoked':True,'credentials_file':str(path)},indent=2))
