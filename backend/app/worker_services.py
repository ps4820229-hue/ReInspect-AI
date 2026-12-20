"""Shared worker/task helpers; no network or physical execution."""
from sqlalchemy import select,or_
from fastapi import HTTPException
from .db import now,uid
from .models import User,Membership,Technician,Assignment,Notification,Ticket,WorkerUpdate,ManagementRecord,Checkpoint,Robot,Capability
from .services import audit
from .security import membership_access

WORKING_STATES=['accepted','in_progress','on_hold']
ACTIVE_STATES=['offered',*WORKING_STATES,'repair_submitted']

def worker_identity(db,user):
 t=db.scalar(select(Technician).where(Technician.user_id==user.id))
 if not t:raise HTTPException(403,'An approved technician identity is required')
 return t

def working(db,tech_id):
 return list(db.scalars(select(Assignment).join(Ticket,Ticket.id==Assignment.ticket_id).where(Assignment.technician_id==tech_id,Assignment.state.in_(WORKING_STATES),Ticket.technician_id==tech_id,Ticket.status.not_in(['CLOSED','REJECTED']))))

def availability(db,t):
 return 'busy' if t.availability=='available' and working(db,t.id) else t.availability

def refresh_available(db,t):
 t.available=t.availability=='available' and not working(db,t.id)

def notify(db,pid,user_id,title,message,ticket_id=None,key=None):
 if key and db.scalar(select(Notification.id).where(Notification.user_id==user_id,Notification.event_key==key)):return False
 db.add(Notification(property_id=pid,user_id=user_id,title=title,message=message,ticket_id=ticket_id,event_key=key));return True

def notify_managers(db,pid,title,message,ticket_id,key):
 for u in db.scalars(select(User).join(Membership,Membership.user_id==User.id).where(Membership.property_id==pid,Membership.state=='active',or_(Membership.expires_at==None,Membership.expires_at>now()),User.role.in_(['manager','admin']),User.active==True)):
  notify(db,pid,u.id,title,message,ticket_id,key+':'+u.id)

def assignment_created(db,t,tech,actor_id,notes='Manager assigned this work order'):
 # One active technician per work order. Earlier attribution/evidence remains intact.
 previous_techs=[]
 for old in db.scalars(select(Assignment).where(Assignment.ticket_id==t.id,Assignment.state.in_(ACTIVE_STATES))):
  old.state='superseded'
  if not old.completed_at:old.completed_at=now()
  previous=db.get(Technician,old.technician_id)
  if previous:previous_techs.append(previous)
  if previous and previous.user_id:notify(db,t.property_id,previous.user_id,'Task reassigned','This work order has been reassigned by property management.',t.id,'reassigned:'+old.id)
 t.technician_id=tech.id
 a=Assignment(id=uid('AS-'),property_id=t.property_id,ticket_id=t.id,technician_id=tech.id,assigned_by=actor_id,notes=notes,state='offered');db.add(a);db.flush()
 for previous in previous_techs:refresh_available(db,previous)
 if tech.user_id:notify(db,t.property_id,tech.user_id,'New assignment','You have a new '+t.category.replace('_',' ')+' assignment at '+db.get(Checkpoint,t.checkpoint_id).name+'.',t.id,'assignment:'+a.id)
 audit(db,t.property_id,actor_id,'worker.assignment_offered',a.id,{'ticket_id':t.id,'technician_id':tech.id});return a

def notify_ticket_workers(db,t,message,event_key=None):
 if t.status not in ['IN_PROGRESS','AWAITING_VERIFICATION','VERIFIED','CLOSED','REOPENED','HUMAN_REVIEW']:return
 tech=db.get(Technician,t.technician_id) if t.technician_id else None
 if not tech or not tech.user_id:return
 titles={'IN_PROGRESS':'Work started','AWAITING_VERIFICATION':'Repair submission received','VERIFIED':'Verification completed','CLOSED':'Task closed','REOPENED':'Task reopened','HUMAN_REVIEW':'Manager review required'}
 texts={'IN_PROGRESS':'Work is now in progress.','AWAITING_VERIFICATION':'Your repair has been submitted for verification.','VERIFIED':'The independent review is complete. Manager closure is pending.','CLOSED':'The manager has approved final closure of this work order.','REOPENED':'The manager or resident has requested further work. Review the latest evidence before continuing.','HUMAN_REVIEW':'This repair requires an independent human review.'}
 notify(db,t.property_id,tech.user_id,titles[t.status],texts[t.status],t.id,(event_key+':worker:'+tech.user_id) if event_key else None)
 if t.status in ['CLOSED','REJECTED']:refresh_available(db,tech)

def ticket_settings(db,t):
 row=db.scalar(select(ManagementRecord).where(ManagementRecord.property_id==t.property_id,ManagementRecord.kind=='ticket',ManagementRecord.subject_id==t.id))
 return row.payload if row else {}

def verification_eligibility(db,t):
 cp=db.get(Checkpoint,t.checkpoint_id);reasons=[]
 if cp.access_scope!='shared':reasons.append('Private-unit location requires authorised human inspection.')
 if not cp.active or cp.x is None or cp.y is None:reasons.append('No commissioned shared navigation destination is available.')
 if t.category not in ['corridor_obstruction','garbage','floor_damage','plastic_bottle','cardboard_box']:reasons.append('This repair category cannot be certified by object detection alone.')
 mapped=db.scalar(select(ManagementRecord).where(ManagementRecord.kind=='map',ManagementRecord.subject_id==cp.floor_id,ManagementRecord.property_id==t.property_id))
 if not mapped:reasons.append('A verified property occupancy map is unavailable.')
 hardware=False
 for r in db.scalars(select(Robot).where(Robot.property_id==t.property_id,Robot.floor_id==cp.floor_id,Robot.source=='physical',Robot.connection=='online')):
  cap=db.scalar(select(Capability).where(Capability.robot_id==r.id,Capability.name=='reinspection',Capability.enabled==True,Capability.physical_verified==True))
  if cap and r.battery is not None and r.battery>=20 and r.camera_available:hardware=True
 if not hardware:reasons.append('Commissioned, available reinspection hardware and camera are unavailable.')
 # This distribution has no physical execution approval, even if inventory is declared.
 reasons.append('Physical execution is disabled in this software distribution.')
 return {'method':'human','eligible_for_physical_execution':False,'reasons':reasons,'requires_manager_approval':True}

def validate_assignment(db,tech,pid):
 if tech.property_id!=pid or not tech.available or availability(db,tech)!='available':raise HTTPException(409,'Choose an available technician in this property')
 if tech.user_id:
  u=db.get(User,tech.user_id);m=db.scalar(select(Membership).where(Membership.user_id==tech.user_id,Membership.property_id==pid))
  if not u or not u.active or not m or not membership_access(m,u.role):raise HTTPException(409,'This worker does not have active, approved property access')

def create_due_reminders(db):
 """Derive one reminder per real stored deadline; never advances any task state."""
 from datetime import datetime,timezone
 count=0
 for a in db.scalars(select(Assignment).join(Ticket,Ticket.id==Assignment.ticket_id).where(Assignment.state.in_(ACTIVE_STATES),Ticket.technician_id==Assignment.technician_id,Ticket.status.not_in(['CLOSED','REJECTED']))):
  t=db.get(Ticket,a.ticket_id);tech=db.get(Technician,a.technician_id);due=ticket_settings(db,t).get('due_at')
  if not tech or not tech.user_id or not due:continue
  try:expired=datetime.fromisoformat(due)<=datetime.now(timezone.utc)
  except (ValueError,TypeError):continue
  m=db.scalar(select(Membership).where(Membership.user_id==tech.user_id,Membership.property_id==t.property_id,Membership.state=='active',or_(Membership.expires_at==None,Membership.expires_at>now())))
  user=db.get(User,tech.user_id)
  if expired and m and user and user.active and membership_access(m,user.role):
   if notify(db,t.property_id,tech.user_id,'Task deadline reached','The recorded deadline for '+t.id+' has passed. Update progress or contact property management.',t.id,'due:'+a.id+':'+due):count+=1
 return count

async def run_worker_reminders():
 import asyncio
 from .db import SessionLocal
 while True:
  with SessionLocal() as db:create_due_reminders(db);db.commit()
  await asyncio.sleep(60)
