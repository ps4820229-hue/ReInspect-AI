"""Material support lifecycle. No live fleet client or physical dispatch exists here."""
import hashlib,json,secrets,math
from datetime import datetime,timezone,timedelta
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException
from pydantic import Field,AwareDatetime,model_validator,StrictFloat
from sqlalchemy import String,Text,Integer,ForeignKey,JSON,select,or_,func,update
from sqlalchemy.orm import Mapped,mapped_column
from .db import Base,get_db,now,uid
from .models import Scoped,User,Membership,SupportRequest,Checkpoint,Robot,Capability,Mission,MissionEvent,ManagementRecord,Floor,Ticket,Complaint,Observation,Technician
from .security import membership_access,manager,worker,integrator,scope,properties,record,token_hash,current_user
from .resident_access import Input
from .services import audit,dump
from .worker_services import notify,notify_managers

STATES=['REQUESTED','APPROVED','PREPARING','READY_FOR_PICKUP','AWAITING_DISPATCH','TRAVELLING_TO_PICKUP','AWAITING_LOADING','LOADED','IN_TRANSIT','ARRIVED','AWAITING_RECEIPT','DELIVERED','REJECTED','CANCELLED','ON_HOLD','FAILED','RETURN_REQUIRED']
TERMINAL=['DELIVERED','REJECTED','CANCELLED']
ROBOT_STATES=['TRAVELLING_TO_PICKUP','AWAITING_LOADING','LOADED','IN_TRANSIT','ARRIVED','AWAITING_RECEIPT']
class Delivery(Scoped,Base):
 __tablename__='deliveries'
 support_request_id:Mapped[str]=mapped_column(ForeignKey('support_requests.id'),unique=True)
 status:Mapped[str]=mapped_column(String(40),default='REQUESTED')
 plan:Mapped[dict]=mapped_column(JSON,default=dict)
 mission_id:Mapped[str|None]=mapped_column(ForeignKey('missions.id'),nullable=True,unique=True)
 updated_at:Mapped[str]=mapped_column(String(40),default=now)
 completed_at:Mapped[str|None]=mapped_column(String(40),nullable=True)
 revision:Mapped[int]=mapped_column(Integer,default=1,server_default='1')
 receipt_hash:Mapped[str|None]=mapped_column(String(64),nullable=True)
 receipt_expires_at:Mapped[str|None]=mapped_column(String(40),nullable=True)
 receipt_attempts:Mapped[int]=mapped_column(Integer,default=0,server_default='0')
 receipt:Mapped[dict|None]=mapped_column(JSON,nullable=True)
 __mapper_args__={'version_id_col':revision}
class DeliveryEvent(Scoped,Base):
 __tablename__='delivery_events'
 delivery_id:Mapped[str]=mapped_column(ForeignKey('deliveries.id'),index=True)
 actor_id:Mapped[str|None]=mapped_column(ForeignKey('users.id'),nullable=True)
 kind:Mapped[str]=mapped_column(String(80))
 from_status:Mapped[str|None]=mapped_column(String(40),nullable=True)
 to_status:Mapped[str]=mapped_column(String(40))
 details:Mapped[dict]=mapped_column(JSON,default=dict)
 external_id:Mapped[str|None]=mapped_column(String(120),unique=True,nullable=True)
 payload_hash:Mapped[str|None]=mapped_column(String(64),nullable=True)
router=APIRouter(prefix='/api/v1')
def config(db,pid,kind):return {r.subject_id:r.payload for r in db.scalars(select(ManagementRecord).where(ManagementRecord.property_id==pid,ManagementRecord.kind=='delivery_'+kind))}
def setting(db,pid,kind,id,data):
 r=db.scalar(select(ManagementRecord).where(ManagementRecord.property_id==pid,ManagementRecord.kind=='delivery_'+kind,ManagementRecord.subject_id==id))
 if r:r.payload=data;r.updated_at=now()
 else:r=ManagementRecord(property_id=pid,kind='delivery_'+kind,subject_id=id,payload=data);db.add(r)
 db.flush();return r

def progress_resident(db,s,title,message,key):
 if not s.ticket_id:return
 from .resident_api import notify_event
 for c in db.scalars(select(Complaint).where(Complaint.ticket_id==s.ticket_id,Complaint.status.not_in(['withdrawn','rejected']))):
  notify_event(db,s.property_id,c.resident_id,title,message,c.id,key+':'+c.id)

def ensure_delivery(db,s,actor_id=None):
 d=db.scalar(select(Delivery).where(Delivery.support_request_id==s.id))
 if d:return d
 state=s.status if s.status in ['REQUESTED','APPROVED','REJECTED','CANCELLED'] else 'ON_HOLD'
 d=Delivery(id='DEL-'+s.id,property_id=s.property_id,support_request_id=s.id,status=state,plan={});db.add(d);db.flush()
 db.add(DeliveryEvent(property_id=s.property_id,delivery_id=d.id,actor_id=actor_id,kind='request_linked',to_status=state,details={'support_request_id':s.id,'legacy_status':s.status}))
 if state=='REQUESTED':progress_resident(db,s,'Maintenance supplies requested','Maintenance supplies have been requested for your repair.','supplies:'+d.id)
 return d

def emit(db,d,target,actor,kind,note='',extra=None):
 previous=d.status
 if target=='ON_HOLD':d.plan={**d.plan,'hold_from':previous,'hold_authority':'fleet' if kind=='fleet_event' else 'application'}
 d.status=target;d.updated_at=now();s=db.get(SupportRequest,d.support_request_id)
 ev=DeliveryEvent(id=uid('DE-'),property_id=d.property_id,delivery_id=d.id,actor_id=actor,kind=kind,from_status=previous,to_status=target,details={'note':note,**(extra or {})});db.add(ev);db.flush()
 titles={'APPROVED':'Material request approved','PREPARING':'Supplies being prepared','ARRIVED':'Supplies arrived','AWAITING_RECEIPT':'Confirm materials received','DELIVERED':'Materials received','REJECTED':'Material request declined','CANCELLED':'Material request cancelled','ON_HOLD':'Delivery on hold','FAILED':'Delivery requires attention','RETURN_REQUIRED':'Delivery discrepancy reported'}
 if target in titles:notify(db,d.property_id,s.requested_by,titles[target],note or titles[target]+'.',s.ticket_id,'delivery:'+ev.id)
 if target in ['ON_HOLD','FAILED','RETURN_REQUIRED']:notify_managers(db,d.property_id,'Delivery requires attention',note,s.ticket_id,'delivery-attention:'+ev.id)
 if target in ['APPROVED','PREPARING','ON_HOLD']:
  progress_resident(db,s,'Waiting for replacement materials','Your repair is waiting for approved replacement materials.','delivery:'+ev.id)
 if target=='DELIVERED':progress_resident(db,s,'Materials received','The maintenance team has received materials for your repair.','delivery:'+ev.id)
 audit(db,d.property_id,actor,'delivery.'+kind,d.id,{'from':previous,'to':target,'note':note})
 if d.plan.get('schedule_id') and target in ['DELIVERED','FAILED','RETURN_REQUIRED','ON_HOLD','REJECTED']:
  from .scheduling import WorkflowSchedule,refresh_outcomes
  refresh_outcomes(db,db.get(WorkflowSchedule,d.plan['schedule_id']))
 return ev

def active_person(db,id,pid):
 if not id:return False
 u=db.get(User,id);m=db.scalar(select(Membership).where(Membership.user_id==id,Membership.property_id==pid,Membership.state=='active',or_(Membership.expires_at==None,Membership.expires_at>now())))
 return bool(u and u.active and u.role in ['manager','worker'] and m and membership_access(m,u.role))

def point_reasons(db,pid,id,kind):
 cp=db.get(Checkpoint,id) if id else None;reasons=[]
 if not cp or cp.property_id!=pid:return ['Select an authorised '+kind+' checkpoint']
 if cp.access_scope!='shared' or not cp.active or cp.x is None or cp.y is None:reasons.append('Transport requires an active shared checkpoint with mapped coordinates')
 cfg=config(db,pid,'station').get(id,{})
 if not cfg.get('commissioned') or not cfg.get(kind) or cfg.get('restricted'):reasons.append('The '+kind+' location is not commissioned for this operation')
 if not db.scalar(select(ManagementRecord.id).where(ManagementRecord.property_id==pid,ManagementRecord.kind=='map',ManagementRecord.subject_id==cp.floor_id)):reasons.append('A verified floor occupancy map is required')
 return reasons

def eligibility(db,d,include_distribution=True):
 s=db.get(SupportRequest,d.support_request_id);p=d.plan;reasons=[]
 items=p.get('approved_items',[]);catalog=config(db,d.property_id,'catalogue')
 if not items:reasons.append('Approved material quantities are required')
 weight=0;dimensions=[0,0,0]
 for item in items:
  entry=catalog.get(item.get('catalogue_id'),{})
  if not entry.get('approved') or entry.get('hazardous') or entry.get('flammable') or not entry.get('packaged'):reasons.append('Material is not in the approved packaged supplies catalogue: '+item.get('name','Unknown'))
  qty=item.get('quantity',0)
  if not isinstance(qty,(int,float)) or isinstance(qty,bool) or not math.isfinite(qty) or qty<=0:reasons.append('Approved quantities must be positive finite numbers')
  if item.get('category')!=entry.get('category') or item.get('name')!=entry.get('name'):reasons.append('Approved material identity must match its catalogue entry')
  if item.get('unit')!=entry.get('unit'):reasons.append('Material unit must match the approved catalogue')
  if not entry.get('unit_weight_kg') or not entry.get('dimensions_cm'):reasons.append('Verified material weight and dimensions are required')
  else:
   weight+=entry['unit_weight_kg']*qty
   dimensions=[max(dimensions[i],entry['dimensions_cm'][i]) for i in range(3)]
  if entry.get('liquid') and not entry.get('liquid_approved'):reasons.append('Liquid supplies require specific verified material approval')
 pickup=p.get('pickup_checkpoint_id');destination=p.get('destination_checkpoint_id') or s.destination_checkpoint_id
 reasons+=point_reasons(db,d.property_id,pickup,'pickup')+point_reasons(db,d.property_id,destination,'delivery')
 a=db.get(Checkpoint,pickup) if pickup else None;b=db.get(Checkpoint,destination) if destination else None
 if a and b and a.floor_id!=b.floor_id:reasons.append('Cross-floor transport and elevator operation are unsupported')
 if not active_person(db,p.get('loader_id'),d.property_id):reasons.append('Select authorised loading personnel')
 r=db.get(Robot,p.get('robot_id')) if p.get('robot_id') else None;cargo=config(db,d.property_id,'cargo').get(r.id,{}) if r else {}
 if not r or r.property_id!=d.property_id:reasons.append('Select a registered robot in this property')
 else:
  if a and r.floor_id!=a.floor_id:reasons.append('Robot is not commissioned on the pickup floor')
  age=(datetime.now(timezone.utc)-datetime.fromisoformat(r.last_seen)).total_seconds() if r.last_seen else None
  if r.connection!='online' or age is None or not -5<=age<=15:reasons.append('Fresh genuine robot telemetry is required')
  if r.source!='physical':reasons.append('A verified physical robot is required')
  if r.battery is None or r.battery<cargo.get('minimum_battery_percent',20):reasons.append('Measured battery is unavailable or below the configured minimum')
  if r.status not in ['available','idle']:reasons.append('Robot is not available')
  conflict=db.scalar(select(Mission.id).where(Mission.robot_id==r.id,Mission.id!=(d.mission_id or ''),Mission.status.in_(['QUEUED','RUNNING'])))
  if conflict:reasons.append('Robot already has an incompatible queued or active mission')
  for other in db.scalars(select(Delivery).where(Delivery.id!=d.id,Delivery.status.in_(['AWAITING_DISPATCH',*ROBOT_STATES]))):
   if other.plan.get('robot_id')==r.id:reasons.append('Robot is reserved for another delivery');break
  cap=db.scalar(select(Capability).where(Capability.robot_id==r.id,Capability.name=='material_delivery',Capability.enabled==True,Capability.physical_verified==True))
  if not cap or not cargo.get('commissioned') or not cargo.get('attachment_verified'):reasons.append('Material transport capability and cargo attachment must be independently commissioned')
  if not cargo.get('verified_max_payload_kg'):reasons.append('Verified payload capacity is unknown')
  elif weight>cargo['verified_max_payload_kg']:reasons.append('Approved cargo exceeds verified payload capacity')
  if not cargo.get('dimensions_cm') or any(dimensions[i]>cargo['dimensions_cm'][i] for i in range(3)):reasons.append('Cargo dimensions exceed or lack verified usable dimensions')
  if not p.get('packing_verified'):reasons.append('Packed load fit and securing must be independently confirmed')
  if not cargo.get('containment_verified'):reasons.append('Suitable cargo containment is unverified')
  if any(catalog.get(i.get('catalogue_id'),{}).get('liquid') for i in items) and not cargo.get('liquid_containment_verified'):reasons.append('Verified liquid containment is required')
  if any(i.get('category') not in cargo.get('approved_categories',[]) for i in items):reasons.append('Cargo category is not approved for this attachment')
 if include_distribution:reasons.append('Physical dispatch is disabled in this software distribution')
 return {'eligible':not reasons,'physical_dispatch_enabled':False,'reasons':list(dict.fromkeys(reasons)),'calculated_payload_kg':round(weight,4) if items else None,'route':[]}

def view(db,d,include_manager=False):
 s=db.get(SupportRequest,d.support_request_id);p=d.plan
 result={'id':d.id,'support_request_id':s.id,'ticket_id':s.ticket_id,'assignment_id':s.assignment_id,'status':d.status,'revision':d.revision,'requested_at':s.created_at,'updated_at':d.updated_at,'completed_at':d.completed_at,'requested_items':s.items,'reason':s.reason,'request_notes':p.get('request_notes',''),'evidence_id':s.evidence_id,'urgency':s.urgency,'approved_items':p.get('approved_items',[]),'destination_checkpoint_id':p.get('destination_checkpoint_id') or s.destination_checkpoint_id,'destination':None,'pickup_checkpoint_id':p.get('pickup_checkpoint_id'),'mission_id':d.mission_id,'receipt':d.receipt,'timeline':[{'id':e.id,'kind':e.kind,'from_status':e.from_status,'status':e.to_status,'timestamp':e.created_at,'note':e.details.get('note',''),'source':e.details.get('source','application')} for e in db.scalars(select(DeliveryEvent).where(DeliveryEvent.delivery_id==d.id).order_by(DeliveryEvent.created_at,DeliveryEvent.id))],'request_type':p.get('request_type','work_order'),'workflow_name':p.get('workflow_name'),'occurrence':p.get('occurrence'),'leg':p.get('leg'),'leg_count':p.get('leg_count'),'scheduled_at':p.get('scheduled_at'),'can_withdraw':d.status in ['REQUESTED','APPROVED'] and not p.get('schedule_id'),'can_receive':d.status=='AWAITING_RECEIPT'}
 cp=db.get(Checkpoint,result['destination_checkpoint_id']) if result['destination_checkpoint_id'] else None
 if cp:result['destination']=cp.name
 if include_manager:result.update({'property_id':d.property_id,'requested_by':s.requested_by,'worker_name':db.get(User,s.requested_by).name,'plan':p,'eligibility':eligibility(db,d)})
 return result

@router.get('/worker/deliveries')
def worker_deliveries(user=Depends(worker),db=Depends(get_db)):
 rows=[]
 for d in db.scalars(select(Delivery).join(SupportRequest,SupportRequest.id==Delivery.support_request_id).where(or_(SupportRequest.requested_by==user.id,Delivery.plan['loader_id'].as_string()==user.id),Delivery.property_id.in_(properties(db,user))).order_by(Delivery.created_at.desc())):
  s=db.get(SupportRequest,d.support_request_id);v=view(db,d);v['can_receive']=v['can_receive'] and s.requested_by==user.id;v['can_withdraw']=v['can_withdraw'] and s.requested_by==user.id;v['can_load']=d.status=='AWAITING_LOADING' and d.plan.get('loader_id')==user.id;rows.append(v)
 return rows
@router.get('/manager/material-deliveries')
def deliveries(property_id:str,user=Depends(manager),db=Depends(get_db)):
 scope(db,user,property_id)
 return {'deliveries':[view(db,d,True) for d in db.scalars(select(Delivery).where(Delivery.property_id==property_id).order_by(Delivery.created_at.desc()))], 'catalogue':config(db,property_id,'catalogue'),'stations':config(db,property_id,'station'),'cargo':config(db,property_id,'cargo'),'physical_dispatch_enabled':False}

class CatalogueInput(Input):
 property_id:str
 name:str=Field(min_length=2,max_length=160)
 category:str=Field(min_length=2,max_length=80)
 unit:str=Field(min_length=1,max_length=40)
 approved:bool=False
 packaged:bool=True
 hazardous:bool=False
 flammable:bool=False
 liquid:bool=False
 liquid_approved:bool=False
 unit_weight_kg:float|None=Field(default=None,gt=0,le=100000,strict=True)
 dimensions_cm:list[StrictFloat]|None=Field(default=None,min_length=3,max_length=3)
 evidence:str=Field(default='',max_length=2000)
 @model_validator(mode='after')
 def safe(self):
  if self.dimensions_cm and any(not math.isfinite(v) or v<=0 for v in self.dimensions_cm):raise ValueError('Dimensions must be positive and finite')
  if self.approved and (self.hazardous or self.flammable or not self.packaged):raise ValueError('Hazardous, flammable and unsecured supplies cannot be approved')
  if self.approved and (not self.unit_weight_kg or not self.dimensions_cm or len(self.evidence.strip())<10):raise ValueError('Approval requires measured weight, dimensions and verification record')
  if self.approved and self.liquid and not self.liquid_approved:raise ValueError('Liquids require explicit verified approval')
  return self
@router.put('/manager/material-catalogue/{id}')
def catalogue(id:str,data:CatalogueInput,user=Depends(manager),db=Depends(get_db)):
 scope(db,user,data.property_id);setting(db,data.property_id,'catalogue',id,data.model_dump(exclude={'property_id'}));audit(db,data.property_id,user.id,'delivery.catalogue_updated',id,{'approved':data.approved});return {'id':id,**data.model_dump()}
class StationInput(Input):
 kind:Literal['storage','maintenance_room','pickup','delivery','both']
 pickup:bool=False
 delivery:bool=False
 commissioned:bool=False
 restricted:bool=False
 evidence:str=Field(default='',max_length=2000)
@router.put('/manager/delivery-stations/{id}')
def station(id:str,data:StationInput,user=Depends(manager),db=Depends(get_db)):
 cp=record(db,Checkpoint,id,user)
 if cp.access_scope!='shared' or not cp.active or cp.x is None or cp.y is None:raise HTTPException(422,'Private, inactive or unmapped locations cannot be delivery stations')
 if data.commissioned and (data.restricted or len(data.evidence.strip())<10):raise HTTPException(422,'Commissioning requires an independent reachable-location record and no restriction')
 setting(db,cp.property_id,'station',id,data.model_dump());audit(db,cp.property_id,user.id,'delivery.station_updated',id,{'commissioned':data.commissioned});return {'checkpoint_id':id,**data.model_dump()}
class CargoInput(Input):
 commissioned:bool=False
 attachment_verified:bool=False
 verified_max_payload_kg:float|None=Field(default=None,gt=0,le=100000,strict=True)
 dimensions_cm:list[StrictFloat]|None=Field(default=None,min_length=3,max_length=3)
 approved_categories:list[str]=Field(default_factory=list,max_length=50)
 load_sensor_available:bool|None=None
 containment_verified:bool=False
 liquid_containment_verified:bool=False
 minimum_battery_percent:float=Field(default=20,ge=0,le=100)
 evidence:str=Field(default='',max_length=2000)
 @model_validator(mode='after')
 def dimensions(self):
  if self.dimensions_cm and any(not math.isfinite(v) or v<=0 for v in self.dimensions_cm):raise ValueError('Dimensions must be positive and finite')
  if self.commissioned and (not self.attachment_verified or not self.verified_max_payload_kg or not self.dimensions_cm or not self.approved_categories or not self.containment_verified or len(self.evidence.strip())<10):raise ValueError('Commissioning requires independently verified attachment, capacity, dimensions, containment, categories and record')
  return self
@router.put('/manager/robots/{id}/cargo')
def cargo(id:str,data:CargoInput,user=Depends(manager),db=Depends(get_db)):
 r=record(db,Robot,id,user);setting(db,r.property_id,'cargo',id,data.model_dump())
 # A cargo declaration makes the software request type selectable. It never
 # grants the independently commissioned physical execution capability.
 cap=db.scalar(select(Capability).where(Capability.robot_id==r.id,Capability.name=='material_delivery'))
 declared=data.commissioned and data.attachment_verified
 if not cap:db.add(Capability(property_id=r.property_id,robot_id=r.id,name='material_delivery',enabled=declared,physical_verified=False))
 else:
  cap.enabled=declared
  if not declared:cap.physical_verified=False
 audit(db,r.property_id,user.id,'delivery.cargo_updated',id,{'commissioned':data.commissioned,'physical_authority_granted':False});return data.model_dump()

class ApprovedItem(Input):
 catalogue_id:str
 name:str=Field(min_length=1,max_length=160)
 category:str=Field(min_length=1,max_length=80)
 quantity:float=Field(gt=0,le=100000,strict=True)
 unit:str=Field(min_length=1,max_length=40)
class Plan(Input):
 revision:int=Field(ge=1,strict=True)
 approved_items:list[ApprovedItem]=Field(min_length=1,max_length=20)
 pickup_checkpoint_id:str
 destination_checkpoint_id:str
 loader_id:str
 robot_id:str|None=None
 scheduled_at:AwareDatetime|None=None
 packing_verified:bool=False
 note:str=Field(min_length=3,max_length=2000)
@router.put('/manager/material-deliveries/{id}/plan')
def plan(id:str,data:Plan,user=Depends(manager),db=Depends(get_db)):
 d=record(db,Delivery,id,user)
 transportation_gate(db,d)
 if d.plan.get('schedule_id'):
  for field in ('pickup_checkpoint_id','destination_checkpoint_id','loader_id','robot_id'):
   if getattr(data,field)!=d.plan.get(field):raise HTTPException(409,'Scheduled stops, robot and personnel are immutable; create a new reviewed schedule')
 if d.mission_id or d.revision!=data.revision or d.status not in ['REQUESTED','APPROVED','PREPARING','READY_FOR_PICKUP','ON_HOLD']:raise HTTPException(409,'Refresh this delivery; its plan cannot be changed at this stage')
 if len({i.catalogue_id for i in data.approved_items})!=len(data.approved_items):raise HTTPException(422,'List each approved material once')
 for cp_id in [data.pickup_checkpoint_id,data.destination_checkpoint_id]:
  cp=record(db,Checkpoint,cp_id,user)
  if cp.property_id!=d.property_id or cp.access_scope!='shared' or not cp.active:raise HTTPException(422,'Select shared property checkpoints')
 if not active_person(db,data.loader_id,d.property_id):raise HTTPException(422,'Select approved loading personnel')
 if data.robot_id:
  robot=record(db,Robot,data.robot_id,user)
  if robot.property_id!=d.property_id:raise HTTPException(422,'Robot property mismatch')
 saved=data.model_dump(mode='json',exclude={'revision'})
 if d.plan.get('schedule_id'):saved['scheduled_at']=d.plan.get('scheduled_at')
 d.plan={**d.plan,**saved};d.updated_at=now();db.flush();audit(db,d.property_id,user.id,'delivery.plan_updated',d.id,{'note':data.note});return view(db,d,True)

class Decision(Input):
 revision:int=Field(ge=1,strict=True)
 action:Literal['approve','reject','prepare','ready','schedule','dispatch','cancel','hold','resume','manual_handoff','return_resolved','request_cancellation']
 reason:str=Field(min_length=3,max_length=2000)
 attested:bool=False
 received_items:list[dict]=Field(default_factory=list,max_length=20)
@router.post('/manager/material-deliveries/{id}/decision')
def decision(id:str,data:Decision,user=Depends(manager),db=Depends(get_db)):
 d=record(db,Delivery,id,user);s=db.get(SupportRequest,d.support_request_id)
 if d.revision!=data.revision:raise HTTPException(409,'Delivery changed. Refresh before continuing.')
 if data.action=='request_cancellation':
  if d.status not in ROBOT_STATES+['ON_HOLD']:raise HTTPException(409,'Only active journeys require fleet cancellation requests')
  emit(db,d,d.status,user.id,'cancellation_requested',data.reason,{'source':'application','requires_fleet_confirmation':True});db.flush();return view(db,d,True)
 if data.action in ['approve','prepare','ready','schedule','resume']:transportation_gate(db,d)
 if data.action=='dispatch':raise HTTPException(403,{'message':'Physical dispatch is disabled','eligibility':eligibility(db,d)})
 if data.action=='manual_handoff':
  if d.plan.get('schedule_id'):raise HTTPException(409,'Scheduled cargo trips require individual loading and authenticated recipient confirmation')
  if d.status not in ['APPROVED','PREPARING','READY_FOR_PICKUP','ON_HOLD'] or d.mission_id:raise HTTPException(409,'A manual handoff cannot overwrite a robot journey')
  if not data.attested or len(data.reason.strip())<15:raise HTTPException(422,'Record the actual manual handoff, recipient and independent manager attestation')
  expected=d.plan.get('approved_items') or s.items;receipt_items(data.received_items,expected)
  mismatch=any(actual['quantity']!=item['quantity'] for actual,item in zip(data.received_items,expected))
  target='RETURN_REQUIRED' if mismatch else 'DELIVERED'
  d.receipt={'recipient_id':s.requested_by,'confirmed_by':user.id,'method':'audited_manager_manual_handoff','materials':data.received_items,'discrepancy':data.reason if mismatch else '','timestamp':now(),'record':data.reason}
  if not mismatch:d.completed_at=now();s.status='PROVIDED'
  emit(db,d,target,user.id,'manual_handoff',data.reason,{'source':'manual'});db.flush();return view(db,d,True)
 rules={'approve':(['REQUESTED'],'APPROVED'),'reject':(['REQUESTED'],'REJECTED'),'prepare':(['APPROVED'],'PREPARING'),'ready':(['PREPARING'],'READY_FOR_PICKUP'),'schedule':(['READY_FOR_PICKUP'],'AWAITING_DISPATCH'),'cancel':(['REQUESTED','APPROVED','PREPARING','READY_FOR_PICKUP','AWAITING_DISPATCH'],'CANCELLED'),'hold':(['APPROVED','PREPARING','READY_FOR_PICKUP','AWAITING_DISPATCH'],'ON_HOLD'),'resume':(['ON_HOLD'],'APPROVED'),'return_resolved':(['RETURN_REQUIRED','FAILED'],'CANCELLED')}
 allowed,target=rules[data.action]
 if data.action=='resume':
  if d.plan.get('hold_authority')=='fleet':raise HTTPException(409,'A fleet safety hold requires commissioned fleet resolution; management cannot resume a physical journey')
  target=d.plan.get('hold_from','APPROVED')
  if target not in ['APPROVED','PREPARING','READY_FOR_PICKUP','AWAITING_DISPATCH']:raise HTTPException(409,'Recorded hold requires an authorised fleet resolution')
 if d.status not in allowed:raise HTTPException(409,'Action is not available at the current delivery stage')
 if data.action=='schedule':
  result=eligibility(db,d,False)
  if not result['eligible']:raise HTTPException(409,{'message':'Delivery planning is blocked','reasons':result['reasons']})
  if not d.plan.get('schedule_id') and d.plan.get('scheduled_at') and datetime.fromisoformat(d.plan['scheduled_at'])<datetime.now(timezone.utc):raise HTTPException(422,'Choose a future scheduled time')
  r=db.get(Robot,d.plan['robot_id']);cp=db.get(Checkpoint,d.plan['pickup_checkpoint_id']);f=db.get(Floor,cp.floor_id)
  m=Mission(id=uid('MS-'),property_id=d.property_id,robot_id=r.id,ticket_id=s.ticket_id,type='material_delivery',status='PENDING_APPROVAL',priority=s.urgency,checkpoint_ids=[cp.id,d.plan['destination_checkpoint_id']],map_id=f.map_id,map_revision=f.map_revision,source='physical',route=[]);db.add(m);db.flush();d.mission_id=m.id
  db.add(MissionEvent(property_id=d.property_id,mission_id=m.id,kind='delivery_plan_recorded',message='Delivery queued as a plan; no physical dispatch authorised'))
 if target in ['APPROVED','REJECTED','CANCELLED']:s.status=target;s.updated_at=now();s.manager_note=data.reason;s.decided_by=user.id
 if target=='CANCELLED' and d.mission_id:
  m=db.get(Mission,d.mission_id)
  if m and m.status in ['PENDING_APPROVAL','QUEUED']:m.status='CANCELLED';m.completed_at=now();m.failure_reason=data.reason
 emit(db,d,target,user.id,data.action,data.reason);db.flush();return view(db,d,True)

def owned_delivery(db,id,user):
 d=record(db,Delivery,id,user);s=db.get(SupportRequest,d.support_request_id)
 if s.requested_by!=user.id:raise HTTPException(404,'Delivery not found')
 return d,s
class Withdraw(Input):
 revision:int=Field(ge=1,strict=True)
 reason:str=Field(min_length=3,max_length=2000)
@router.post('/worker/deliveries/{id}/withdraw')
def withdraw(id:str,data:Withdraw,user=Depends(worker),db=Depends(get_db)):
 d,s=owned_delivery(db,id,user)
 if d.plan.get('schedule_id'):raise HTTPException(409,'Manage scheduled trips through the workflow schedule')
 if d.revision!=data.revision or d.status not in ['REQUESTED','APPROVED']:raise HTTPException(409,'This request can no longer be withdrawn')
 s.status='CANCELLED';emit(db,d,'CANCELLED',user.id,'worker_withdrawal',data.reason);db.flush();return view(db,d)
class Loading(Input):
 revision:int=Field(ge=1,strict=True)
 note:str=Field(min_length=10,max_length=2000)
 secured:bool
@router.post('/deliveries/{id}/loading')
def loading(id:str,data:Loading,user=Depends(current_user),db=Depends(get_db)):
 if user.role not in ['manager','worker']:raise HTTPException(403,'Authorised loading personnel required')
 d=record(db,Delivery,id,user)
 if d.plan.get('loader_id')!=user.id or not active_person(db,user.id,d.property_id):raise HTTPException(403,'Only the assigned authorised loader may confirm loading')
 transportation_gate(db,d,allow_inflight=True)
 if d.revision!=data.revision or d.status!='AWAITING_LOADING':raise HTTPException(409,'Loading is not available at this stage')
 if not data.secured:raise HTTPException(422,'Confirm the actual cargo is loaded and secured')
 emit(db,d,'LOADED',user.id,'manual_loading',data.note,{'source':'manual'});db.flush();return view(db,d,user.role=='manager')

# This is a protocol receiver, not an execution interface. An external commissioned
# dispatcher must issue an authority record; this distribution deliberately cannot.
class FleetEvent(Input):
 event_id:str=Field(min_length=8,max_length=100)
 delivery_id:str
 mission_id:str
 robot_id:str
 timestamp:AwareDatetime
 status:Literal['TRAVELLING_TO_PICKUP','AWAITING_LOADING','IN_TRANSIT','ARRIVED','AWAITING_RECEIPT','FAILED','ON_HOLD','RETURN_REQUIRED']
 reason:str=Field(default='',max_length=2000)

def apply_fleet_event(db,d,event,actor_id,authority):
 """Called by a separately commissioned receiver or isolated mock tests only."""
 payload=event.model_dump(mode='json');digest=hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest();key='fleet:'+event.event_id
 old=db.scalar(select(DeliveryEvent).where(DeliveryEvent.external_id==key))
 if old:
  if old.delivery_id!=d.id or old.payload_hash!=digest:raise HTTPException(409,'Fleet event ID reused with different content')
  return old
 if authority not in ['commissioned_external_fleet','isolated_mock']:raise HTTPException(403,'Fleet authority required')
 if not d.mission_id or event.mission_id!=d.mission_id or event.robot_id!=d.plan.get('robot_id'):raise HTTPException(409,'Fleet mission correlation mismatch')
 age=(datetime.now(timezone.utc)-event.timestamp).total_seconds()
 if not -5<=age<=60:raise HTTPException(422,'Fleet event is stale or future-dated')
 prior=db.scalar(select(DeliveryEvent).where(DeliveryEvent.delivery_id==d.id,DeliveryEvent.external_id!=None).order_by(DeliveryEvent.created_at.desc()))
 if prior and event.timestamp<=datetime.fromisoformat(prior.details['capture_timestamp']):raise HTTPException(409,'Fleet event is out of order')
 allowed={'TRAVELLING_TO_PICKUP':['AWAITING_DISPATCH'],'AWAITING_LOADING':['TRAVELLING_TO_PICKUP'],'IN_TRANSIT':['LOADED'],'ARRIVED':['IN_TRANSIT'],'AWAITING_RECEIPT':['ARRIVED'],'FAILED':['AWAITING_DISPATCH',*ROBOT_STATES],'ON_HOLD':['AWAITING_DISPATCH',*ROBOT_STATES],'RETURN_REQUIRED':['LOADED','IN_TRANSIT','ARRIVED','AWAITING_RECEIPT']}
 if d.status not in allowed[event.status]:raise HTTPException(409,'Invalid fleet delivery transition')
 if event.status in ['FAILED','ON_HOLD','RETURN_REQUIRED'] and len(event.reason.strip())<3:raise HTTPException(422,'Fleet exceptions require a recorded operational reason')
 ev=emit(db,d,event.status,actor_id,'fleet_event',event.reason,{'source':authority,'capture_timestamp':event.timestamp.isoformat()});ev.external_id=key;ev.payload_hash=digest
 mission=db.get(Mission,d.mission_id)
 if event.status=='TRAVELLING_TO_PICKUP':mission.status='RUNNING';mission.started_at=event.timestamp.isoformat()
 if event.status=='FAILED':mission.status='FAILED';mission.failure_reason=event.reason;mission.completed_at=event.timestamp.isoformat()
 db.flush();return ev
@router.post('/integrations/delivery-events')
def fleet_event(data:FleetEvent,user=Depends(integrator),db=Depends(get_db)):
 d=record(db,Delivery,data.delivery_id,user)
 raise HTTPException(403,'Physical fleet event authority is not commissioned in this distribution. Read-only telemetry cannot authorise delivery transitions.')

def receipt_items(items,approved):
 if not items or len(items)!=len(approved):raise HTTPException(422,'Record every approved material and its received quantity')
 names=set()
 for item,expected in zip(items,approved):
  if set(item)-{'name','quantity','unit'} or item.get('name')!=expected.get('name') or item.get('unit')!=expected.get('unit'):raise HTTPException(422,'Receipt materials must match the approved list in order')
  qty=item.get('quantity')
  if isinstance(qty,bool) or not isinstance(qty,(int,float)) or not math.isfinite(qty) or not 0<=qty<=100000:raise HTTPException(422,'Received quantity must be finite and nonnegative')
class Receipt(Input):
 revision:int=Field(ge=1,strict=True)
 materials:list[dict]=Field(min_length=1,max_length=20)
 discrepancy:str=Field(default='',max_length=2000)
 code:str|None=Field(default=None,max_length=100)
@router.post('/worker/deliveries/{id}/receipt-code')
def issue_receipt_code(id:str,user=Depends(worker),db=Depends(get_db)):
 d,s=owned_delivery(db,id,user)
 if d.status!='AWAITING_RECEIPT':raise HTTPException(409,'Receipt is not available yet')
 code=str(secrets.randbelow(90000000)+10000000);d.receipt_hash=token_hash(d.id+':'+code);d.receipt_expires_at=(datetime.now(timezone.utc)+timedelta(minutes=10)).isoformat();d.receipt_attempts=0;db.flush()
 return {'delivery_id':d.id,'code':code,'expires_at':d.receipt_expires_at,'revision':d.revision,'single_use':True}
@router.post('/worker/deliveries/{id}/receipt')
@router.post('/deliveries/{id}/receipt')
def receipt(id:str,data:Receipt,user=Depends(current_user),db=Depends(get_db)):
 if user.role not in ['manager','worker']:raise HTTPException(403,'Authorised recipient required')
 d,s=owned_delivery(db,id,user)
 if d.status!='AWAITING_RECEIPT' or d.receipt:raise HTTPException(409,'Delivery receipt has already been recorded or is not available')
 if d.revision!=data.revision:raise HTTPException(409,'Delivery changed. Refresh before confirmation')
 if data.code is not None:
  if not d.receipt_hash or not d.receipt_expires_at or d.receipt_expires_at<=now() or d.receipt_attempts>=5:raise HTTPException(410,'Delivery code expired or attempts exhausted')
  if not secrets.compare_digest(d.receipt_hash,token_hash(d.id+':'+data.code)):
   d.receipt_attempts+=1;db.commit();raise HTTPException(422,'Delivery code is incorrect')
 approved=d.plan.get('approved_items') or s.items;receipt_items(data.materials,approved)
 mismatch=any(actual['quantity']!=expected['quantity'] for actual,expected in zip(data.materials,approved))
 if mismatch and len(data.discrepancy.strip())<3:raise HTTPException(422,'Explain missing or incorrect materials')
 d.receipt={'recipient_id':user.id,'confirmed_by':user.id,'method':'single_use_code' if data.code is not None else 'authenticated_recipient','materials':data.materials,'discrepancy':data.discrepancy.strip(),'timestamp':now()};d.receipt_hash=None;d.receipt_expires_at=None
 target='RETURN_REQUIRED' if mismatch or data.discrepancy.strip() else 'DELIVERED'
 if target=='DELIVERED':d.completed_at=now();s.status='PROVIDED'
 if d.mission_id:
  mission=db.get(Mission,d.mission_id);mission.status='COMPLETED' if target=='DELIVERED' else 'FAILED';mission.completed_at=now()
 emit(db,d,target,user.id,'recipient_receipt',data.discrepancy or 'Authenticated recipient confirmed the recorded materials.');db.flush();return view(db,d)
@router.get('/manager/material-deliveries/metrics/summary')
def metrics(property_id:str,user=Depends(manager),db=Depends(get_db)):
 scope(db,user,property_id);rows=list(db.scalars(select(Delivery).where(Delivery.property_id==property_id)));durations=[];categories={}
 for d in rows:
  s=db.get(SupportRequest,d.support_request_id)
  for item in s.items:categories[item.get('category','maintenance_supplies')]=categories.get(item.get('category','maintenance_supplies'),0)+1
  if d.completed_at:durations.append((datetime.fromisoformat(d.completed_at)-datetime.fromisoformat(s.created_at)).total_seconds()/60)
 missions=list(db.scalars(select(Mission).where(Mission.property_id==property_id)));util={}
 for m in missions:
  duration=(datetime.fromisoformat(m.completed_at)-datetime.fromisoformat(m.started_at)).total_seconds() if m.started_at and m.completed_at else None
  if duration is not None:util[m.type]=util.get(m.type,0)+max(0,duration)
 mids=[d.mission_id for d in rows if d.mission_id]
 return {'requests':len(rows),'completed':sum(d.status=='DELIVERED' for d in rows),'pending':sum(d.status not in TERMINAL+['FAILED'] for d in rows),'failed':sum(d.status=='FAILED' for d in rows),'average_request_to_receipt_minutes':round(sum(durations)/len(durations),2) if durations else None,'requested_line_items_by_category':categories,'linked_work_orders':len({db.get(SupportRequest,d.support_request_id).ticket_id for d in rows if db.get(SupportRequest,d.support_request_id).ticket_id}),'passive_inspection_observations':db.scalar(select(func.count()).select_from(Observation).where(Observation.mission_id.in_(mids))) if mids else 0,'recorded_mission_seconds_by_type':util,'physical_dispatch_enabled':False}

# All transportation entry points use SupportRequest + Delivery, including
# independent replenishment and every leg of a repeated workflow.
class TransportationDetails(Input):
 pickup_checkpoint_id:str
 destination_checkpoint_ids:list[str]=Field(min_length=1,max_length=12)
 return_checkpoint_id:str|None=None
 return_trip:bool=False
 items:list[ApprovedItem]=Field(min_length=1,max_length=20)
 robot_id:str|None=None
 loader_id:str
 recipient_id:str
 purpose:str=Field(default='Requested material transportation',min_length=3,max_length=2000)
 waiting_timeout_minutes:int=Field(default=60,ge=5,le=1440,strict=True)

class TransportationInput(TransportationDetails):
 property_id:str
 name:str=Field(min_length=2,max_length=160)
 priority:Literal['low','normal','high','urgent']='normal'

def validate_transportation(db,data,user):
 scope(db,user,data.property_id)
 if len({i.catalogue_id for i in data.items})!=len(data.items) or len({(i.name,i.unit) for i in data.items})!=len(data.items):raise HTTPException(422,'List each material identity once per cargo trip')
 points=[data.pickup_checkpoint_id,*data.destination_checkpoint_ids]
 if data.return_trip:
  if not data.return_checkpoint_id:raise HTTPException(422,'Select a return location')
  points.append(data.return_checkpoint_id)
 floor=None
 for index,id in enumerate(points):
  cp=record(db,Checkpoint,id,user)
  if cp.property_id!=data.property_id or not cp.active or cp.access_scope!='shared' or cp.x is None or cp.y is None:raise HTTPException(422,'Use mapped shared checkpoints in this property')
  if floor and floor!=cp.floor_id:raise HTTPException(422,'Cross-floor transportation is unsupported')
  floor=cp.floor_id
  cfg=config(db,data.property_id,'station').get(id,{})
  if 0<index<len(points)-1 and not cfg.get('pickup'):raise HTTPException(422,'Intermediate stops also require verified pickup permission for the next cargo leg')
  if not cfg.get('commissioned') or cfg.get('restricted') or not cfg.get('pickup' if index==0 else 'delivery'):raise HTTPException(422,'Configure independently verified pickup and delivery locations first')
 if not active_person(db,data.loader_id,data.property_id) or not active_person(db,data.recipient_id,data.property_id):raise HTTPException(422,'Assign authorised loading personnel and recipient')
 if data.robot_id:
  r=record(db,Robot,data.robot_id,user)
  if r.property_id!=data.property_id or r.floor_id!=floor:raise HTTPException(422,'Assign equipment on the transportation floor')
 for item in data.items:
  entry=config(db,data.property_id,'catalogue').get(item.catalogue_id,{})
  if not entry.get('approved') or (entry.get('name'),entry.get('unit'),entry.get('category'))!=(item.name,item.unit,item.category):raise HTTPException(422,'Select approved catalogue materials without changing their identity')
 return floor

def create_transportation_trips(db,data,user,schedule_id,ordinal,planned_at):
 """A station sequence is separate from a whole-workflow occurrence.
 Each leg has a separate request, delivery, loading event and receipt.
 """
 points=[data.pickup_checkpoint_id,*data.destination_checkpoint_ids]
 if data.return_trip:points.append(data.return_checkpoint_id)
 trips=[]
 for leg,(pickup,destination) in enumerate(zip(points,points[1:]),1):
  id='SUP-'+hashlib.sha256(f'{schedule_id}:{ordinal}:{leg}'.encode()).hexdigest()[:24]
  s=SupportRequest(id=id,property_id=data.property_id,assignment_id=None,ticket_id=None,technician_id=None,requested_by=data.recipient_id,kind='materials',items=[i.model_dump() for i in data.items],reason=data.purpose,urgency=data.priority,destination_checkpoint_id=destination,status='REQUESTED',submission_key='transport:'+id)
  db.add(s);db.flush();d=ensure_delivery(db,s,user.id)
  d.plan={'workflow_name':data.name,'schedule_id':schedule_id,'occurrence':ordinal,'leg':leg,'leg_count':len(points)-1,'scheduled_at':planned_at,'pickup_checkpoint_id':pickup,'destination_checkpoint_id':destination,'loader_id':data.loader_id,'recipient_id':data.recipient_id,'robot_id':data.robot_id,'approved_items':[i.model_dump() for i in data.items],'packing_verified':False,'request_type':'transportation','created_by':user.id,'return_leg':data.return_trip and leg==len(points)-1}
  trips.append(d)
 return trips

def cancel_unstarted_trips(db,ids,actor,reason):
 for id in ids:
  d=db.get(Delivery,id)
  if d and d.status in ['REQUESTED','APPROVED','PREPARING','READY_FOR_PICKUP','AWAITING_DISPATCH']:
   s=db.get(SupportRequest,d.support_request_id);s.status='CANCELLED';emit(db,d,'CANCELLED',actor,'schedule_cancelled',reason)

def transportation_gate(db,d,allow_inflight=False):
 if not d.plan.get('schedule_id'):return
 from .scheduling import WorkflowSchedule,WorkflowOccurrence,ordered,refresh_outcomes
 schedule=db.get(WorkflowSchedule,d.plan['schedule_id'])
 refresh_outcomes(db,schedule)
 if schedule.status not in ['active','cancelling'] and not (allow_inflight and d.status in ROBOT_STATES):raise HTTPException(409,'The workflow schedule is paused, cancelled or completed')
 occurrence=db.scalar(select(WorkflowOccurrence).where(WorkflowOccurrence.schedule_id==schedule.id,WorkflowOccurrence.ordinal==d.plan['occurrence']))
 if occurrence.status!='requested':raise HTTPException(409,'This occurrence is waiting for its scheduled time and preceding confirmations')
 previous=[]
 for o in ordered(db,schedule):
  if o.ordinal<occurrence.ordinal and o.status not in ['skipped','cancelled']:previous.extend(o.delivery_ids)
  elif o.id==occurrence.id:
   previous.extend(o.delivery_ids[:o.delivery_ids.index(d.id)]);break
 if any(db.get(Delivery,id).status!='DELIVERED' or not db.get(Delivery,id).receipt for id in previous):
  raise HTTPException(409,'Each preceding cargo trip must have its own completed loading and receipt confirmation')
 f=db.get(Floor,schedule.floor_id)
 if f.map_id!=schedule.map_id or f.map_revision!=schedule.map_revision:raise HTTPException(409,'The workflow references an obsolete map revision')

class SupplyItem(Input):
 catalogue_id:str
 quantity:float=Field(gt=0,le=100000,strict=True)
class SupplyRequestInput(Input):
 property_id:str
 idempotency_key:str=Field(min_length=8,max_length=80,pattern=r'^[A-Za-z0-9_-]+$')
 assignment_id:str|None=None
 purpose:str=Field(min_length=3,max_length=2000)
 destination_checkpoint_id:str
 urgency:Literal['low','normal','high','urgent']='normal'
 items:list[SupplyItem]=Field(min_length=1,max_length=20)
 request_type:Literal['replenishment','return_unused']='replenishment'
 original_delivery_id:str|None=None

@router.get('/worker/supplies/options')
def supplies_options(user=Depends(worker),db=Depends(get_db)):
 from .worker_services import worker_identity
 tech=worker_identity(db,user);scope(db,user,tech.property_id)
 stations=config(db,tech.property_id,'station')
 points=[{'id':cp.id,'name':cp.name,'floor_id':cp.floor_id} for cp in db.scalars(select(Checkpoint).where(Checkpoint.property_id==tech.property_id,Checkpoint.active==True,Checkpoint.access_scope=='shared')) if cp.id in stations and stations[cp.id].get('delivery') and stations[cp.id].get('commissioned') and not stations[cp.id].get('restricted')]
 return {'property_id':tech.property_id,'catalogue':[{'id':id,**c} for id,c in config(db,tech.property_id,'catalogue').items() if c.get('approved')],'locations':points}

@router.post('/worker/supplies',status_code=201)
def request_supplies(data:SupplyRequestInput,user=Depends(worker),db=Depends(get_db)):
 from .worker_services import worker_identity
 import json
 tech=worker_identity(db,user);scope(db,user,data.property_id)
 if tech.property_id!=data.property_id:raise HTTPException(403,'Use your authorised worker property')
 key=user.id+':independent:'+data.idempotency_key;fingerprint=hashlib.sha256(json.dumps(data.model_dump(exclude={'idempotency_key'}),sort_keys=True).encode()).hexdigest()
 old=db.scalar(select(SupportRequest).where(SupportRequest.submission_key==key))
 if old:
  if old.payload_fingerprint!=fingerprint:raise HTTPException(409,'Request key reused with different content')
  return view(db,ensure_delivery(db,old,user.id))
 opts=supplies_options(user,db)
 if data.destination_checkpoint_id not in [p['id'] for p in opts['locations']]:raise HTTPException(422,'Choose a configured authorised delivery location')
 catalogue={i['id']:i for i in opts['catalogue']};items=[]
 if len({i.catalogue_id for i in data.items})!=len(data.items):raise HTTPException(422,'Request each material once')
 for item in data.items:
  c=catalogue.get(item.catalogue_id)
  if not c:raise HTTPException(422,'Choose approved catalogue materials')
  items.append({'catalogue_id':item.catalogue_id,'name':c['name'],'category':c['category'],'unit':c['unit'],'quantity':item.quantity})
 if data.assignment_id:
  from .worker_api import assigned,task_actions
  a,t,actual_tech=assigned(db,data.assignment_id,user)
  if 'support' not in task_actions(db,a,t):raise HTTPException(409,'Link supplies only to your active assignment')
 else:a=t=None
 if data.request_type=='return_unused':
  original,s=owned_delivery(db,data.original_delivery_id,user) if data.original_delivery_id else (None,None)
  if not original or original.status!='DELIVERED' or not original.receipt:raise HTTPException(422,'Select your completed delivery before returning unused materials')
  available={i['name']:i['quantity'] for i in original.receipt['materials']}
  for other in db.scalars(select(Delivery).where(Delivery.id!=original.id,Delivery.status.not_in(['CANCELLED','REJECTED']))):
   if other.plan.get('original_delivery_id')==original.id:
    for i in db.get(SupportRequest,other.support_request_id).items:available[i['name']]=available.get(i['name'],0)-i['quantity']
  if any(i['quantity']>available.get(i['name'],0) for i in items):raise HTTPException(422,'Return quantity exceeds received materials not already requested for return')
 elif data.original_delivery_id:raise HTTPException(422,'Original delivery belongs only to an unused-material return')
 s=SupportRequest(id=uid('SUP-'),property_id=data.property_id,assignment_id=a.id if a else None,ticket_id=t.id if t else None,technician_id=tech.id,requested_by=user.id,kind='materials',items=items,reason=data.purpose.strip(),urgency=data.urgency,destination_checkpoint_id=data.destination_checkpoint_id,status='REQUESTED',submission_key=key,payload_fingerprint=fingerprint)
 db.add(s);db.flush();d=ensure_delivery(db,s,user.id);d.plan={'request_type':data.request_type,'original_delivery_id':data.original_delivery_id}
 notify_managers(db,s.property_id,'Materials requested',s.reason,s.ticket_id,'support:'+s.id)
 audit(db,s.property_id,user.id,'worker.supplies_requested',s.id,{'request_type':data.request_type,'assignment_id':s.assignment_id});db.flush();return view(db,d)

@router.get('/manager/material-deliveries/prerequisites')
def prerequisites(property_id:str,user=Depends(manager),db=Depends(get_db)):
 from .models import Property,Building
 from .admin_models import AdminWorkflow
 scope(db,user,property_id)
 props=db.get(Property,property_id);floors=list(db.scalars(select(Floor).where(Floor.property_id==property_id)))
 robots=list(db.scalars(select(Robot).where(Robot.property_id==property_id)));points=list(db.scalars(select(Checkpoint).where(Checkpoint.property_id==property_id,Checkpoint.active==True,Checkpoint.access_scope=='shared')))
 maps=list(db.scalars(select(ManagementRecord).where(ManagementRecord.property_id==property_id,ManagementRecord.kind=='map')))
 cfg=config(db,property_id,'station');cat=config(db,property_id,'catalogue');cargo=config(db,property_id,'cargo')
 personnel=any(active_person(db,id,property_id) for id in db.scalars(select(Membership.user_id).where(Membership.property_id==property_id)))
 workflows=list(db.scalars(select(AdminWorkflow).where(AdminWorkflow.property_id==property_id,AdminWorkflow.kind=='material_delivery',AdminWorkflow.status=='validated')))
 valid=any(any(f.id==w.floor_id and f.map_id==w.map_id and f.map_revision==w.map_revision for f in floors) for w in workflows)
 rows=[('property','Configure property',bool(props),'/manager/settings'),('floor','Configure building and floor',bool(floors) and bool(db.scalar(select(Building.id).where(Building.property_id==property_id))),'/admin/configuration'),('equipment','Register equipment',bool(robots),'/manager/robots'),('map','Import or publish map',bool(maps),'/admin/maps'),('checkpoint','Configure stations and checkpoints',bool(points),'/admin/maps'),('locations','Configure authorised delivery locations',any(v.get('commissioned') and not v.get('restricted') and v.get('pickup') for v in cfg.values()) and any(v.get('commissioned') and not v.get('restricted') and v.get('delivery') for v in cfg.values()),'/manager/deliveries?setup=stations'),('catalogue','Configure material catalogue',any(c.get('approved') for c in cat.values()),'/manager/deliveries?setup=catalogue'),('cargo','Record verified cargo capabilities',any(c.get('commissioned') and c.get('attachment_verified') for c in cargo.values()),'/manager/deliveries?setup=cargo'),('personnel','Assign authorised personnel',personnel,'/manager/technicians'),('workflow','Validate delivery workflow',valid,'/admin/workflows')]
 return {'steps':[{'id':id,'order':index,'label':label,'complete':done,'href':href} for index,(id,label,done,href) in enumerate(rows,1)],'ready_for_planning':all(r[2] for r in rows),'physical_dispatch_enabled':False}
