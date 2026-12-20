"""Shared operational inbox, explicit property setup and apartment completion.

Configuration writes create records only. This module has no robot transport.
"""
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import select, update
from .db import get_db, now, uid
from .models import Property, Building, Floor, Unit, User, Membership, ManagementRecord, Notification
from .security import admin, manager, resident, current_user, scope, record, properties
from .resident_api import Input, InboxAction, inbox_action, notify_event
from .resident_access import membership_public
from .services import dump, audit
from .worker_services import notify_managers

router = APIRouter(prefix='/api/v1')

def assigned_unit(db, membership):
    unit = db.get(Unit, membership.unit_id) if membership and membership.unit_id else None
    floor = db.get(Floor, unit.floor_id) if unit else None
    building = db.get(Building, floor.building_id) if floor else None
    if not unit or not floor or not building or any(x.property_id != membership.property_id for x in [unit, floor, building]):
        return None
    return unit

@router.post('/notifications/actions')
def notification_actions(data: InboxAction, user=Depends(current_user), db=Depends(get_db)):
    return inbox_action(data, user, db)

class PropertyInput(Input):
    name: str = Field(min_length=2, max_length=160)
    time_zone: str = Field(default='Asia/Kolkata', max_length=80)

@router.post('/admin/properties', status_code=201)
def create_property(data: PropertyInput, user=Depends(admin), db=Depends(get_db)):
    try: ZoneInfo(data.time_zone)
    except (ZoneInfoNotFoundError, ValueError): raise HTTPException(422, 'Choose a valid IANA property timezone')
    name=data.name.strip()
    if len(name)<2: raise HTTPException(422,'Enter a property name')
    p=Property(id=uid('PROP-'), name=name, settings={'time_zone':data.time_zone,'configured':True})
    db.add(p); db.flush()
    db.add(Membership(user_id=user.id, property_id=p.id, state='active'))
    audit(db,p.id,user.id,'property.created',p.id,{'time_zone':data.time_zone})
    return dump(p)

class UnitInput(Input):
    floor_id: str
    name: str = Field(min_length=1, max_length=100)

@router.post('/admin/units', status_code=201)
def create_unit(data:UnitInput,user=Depends(admin),db=Depends(get_db)):
    floor=record(db,Floor,data.floor_id,user)
    building=db.get(Building,floor.building_id)
    if not building or building.property_id!=floor.property_id:raise HTTPException(409,'Invalid floor hierarchy')
    name=data.name.strip()
    if not name:raise HTTPException(422,'Enter an apartment name')
    if db.scalar(select(Unit.id).where(Unit.floor_id==floor.id,Unit.name==name)):raise HTTPException(409,'This apartment already exists on the floor')
    unit=Unit(property_id=floor.property_id,floor_id=floor.id,name=name);db.add(unit);db.flush()
    audit(db,unit.property_id,user.id,'unit.created',unit.id)
    return dump(unit)

from .manager_api import RobotRegistration, register_robot
@router.post('/admin/robots',status_code=201)
def register_equipment(data:RobotRegistration,user=Depends(admin),db=Depends(get_db)):
    # Reuse the exact manager registration path and canonical robot identity.
    return register_robot(data,user,db)

class ManagerScope(Input):
    user_id:str
    property_id:str
    reason:str=Field(min_length=3,max_length=1000)

@router.post('/admin/manager-memberships',status_code=201)
def assign_manager_scope(data:ManagerScope,user=Depends(admin),db=Depends(get_db)):
    scope(db,user,data.property_id)
    target=db.get(User,data.user_id)
    if not target or target.role!='manager' or not target.active:raise HTTPException(422,'Choose an existing active manager account')
    # Only an already shared manager can be selected; arbitrary account discovery
    # or changing roles is never permitted from this configuration interface.
    if not db.scalar(select(Membership.id).where(Membership.user_id==target.id,Membership.property_id.in_(properties(db,user)))):
        raise HTTPException(404,'Manager not found in your existing property scope')
    existing=db.scalar(select(Membership).where(Membership.user_id==target.id,Membership.property_id==data.property_id))
    if existing:
        if existing.state!='active':raise HTTPException(409,'Existing membership must be reviewed separately')
        return {'id':existing.id,'property_id':existing.property_id,'user_id':target.id}
    m=Membership(user_id=target.id,property_id=data.property_id,state='active');db.add(m);db.flush()
    audit(db,m.property_id,user.id,'manager.scope_assigned',m.id,{'user_id':target.id,'reason':data.reason})
    notify_event(db,m.property_id,target.id,'Property access assigned','Administrator assigned your manager account to this property.',event_key='manager-scope:'+m.id)
    return {'id':m.id,'property_id':m.property_id,'user_id':target.id}

class UnitRequest(Input):
    property_id:str
    requested_unit:str=Field(default='',max_length=160)
    reason:str=Field(min_length=3,max_length=1000)

@router.post('/resident/membership-completion',status_code=201)
def request_unit_assignment(data:UnitRequest,user=Depends(resident),db=Depends(get_db)):
    scope(db,user,data.property_id)
    m=db.scalar(select(Membership).where(Membership.user_id==user.id,Membership.property_id==data.property_id))
    if assigned_unit(db,m):raise HTTPException(409,'An apartment is already assigned. Contact management to review a change.')
    r=db.scalar(select(ManagementRecord).where(ManagementRecord.property_id==data.property_id,ManagementRecord.kind=='unit_assignment_request',ManagementRecord.subject_id==user.id))
    if r and r.payload.get('status')=='pending':return {'id':r.id,**r.payload}
    payload={'membership_id':m.id,'user_id':user.id,'status':'pending','requested_unit':data.requested_unit.strip(),'reason':data.reason.strip(),'requested_at':now()}
    if not r:r=ManagementRecord(property_id=data.property_id,kind='unit_assignment_request',subject_id=user.id,payload=payload);db.add(r)
    else:r.payload=payload
    db.flush()
    notify_managers(db,data.property_id,'Apartment assignment requested','A resident needs their apartment membership reviewed.',None,key='unit-request:'+r.id+':'+payload['requested_at'])
    audit(db,data.property_id,user.id,'membership.unit_requested',m.id,{'request_id':r.id})
    return {'id':r.id,**payload}

@router.get('/manager/membership-completion')
def pending_unit_requests(property_id:str,user=Depends(manager),db=Depends(get_db)):
    scope(db,user,property_id)
    return [{'id':r.id,**r.payload} for r in db.scalars(select(ManagementRecord).where(ManagementRecord.property_id==property_id,ManagementRecord.kind=='unit_assignment_request'))]

class UnitAssignment(Input):
    unit_id:str
    expected_unit_id:str|None=None
    reason:str=Field(min_length=3,max_length=1000)

@router.post('/manager/resident-memberships/{id}/unit')
def assign_unit(id:str,data:UnitAssignment,user=Depends(manager),db=Depends(get_db)):
    m=record(db,Membership,id,user);target=db.get(User,m.user_id)
    if target.role!='resident':raise HTTPException(403,'Only resident apartment assignments can be managed here')
    if m.unit_id!=data.expected_unit_id:raise HTTPException(409,'Apartment assignment changed. Refresh before editing.')
    unit=record(db,Unit,data.unit_id,user);floor=db.get(Floor,unit.floor_id);building=db.get(Building,floor.building_id) if floor else None
    if not floor or not building or any(x.property_id!=m.property_id for x in [unit,floor,building]):raise HTTPException(422,'Choose an apartment in this membership property')
    previous=m.unit_id
    changed=db.execute(update(Membership).where(Membership.id==m.id,Membership.unit_id==data.expected_unit_id).values(unit_id=unit.id))
    if changed.rowcount!=1:raise HTTPException(409,'Apartment assignment changed. Refresh before editing.')
    m.unit_id=unit.id
    r=db.scalar(select(ManagementRecord).where(ManagementRecord.property_id==m.property_id,ManagementRecord.kind=='unit_assignment_request',ManagementRecord.subject_id==m.user_id))
    if r:r.payload={**r.payload,'status':'completed','unit_id':unit.id,'resolved_at':now(),'resolved_by':user.id}
    audit(db,m.property_id,user.id,'membership.unit_assigned',m.id,{'previous_unit_id':previous,'unit_id':unit.id,'reason':data.reason.strip()})
    notify_event(db,m.property_id,m.user_id,'Apartment membership updated','Your property manager has assigned your apartment. Review your profile before submitting a private maintenance request.',event_key='unit-assigned:'+uid())
    db.flush()
    return membership_public(db,m)

@router.get('/admin/configuration')
def configuration(property_id:str,user=Depends(admin),db=Depends(get_db)):
    scope(db,user,property_id)
    return {'units':[dump(u) for u in db.scalars(select(Unit).where(Unit.property_id==property_id))],
            'managers':[{'id':u.id,'name':u.name,'username':u.username} for u in db.scalars(select(User).join(Membership,Membership.user_id==User.id).where(Membership.property_id.in_(properties(db,user)),Membership.state=='active',User.role=='manager',User.active==True).distinct())]}
