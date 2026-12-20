"""Explicit passive-device authority, additive to existing v1 role permissions."""
from datetime import datetime, timedelta, timezone
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictBool, model_validator
from sqlalchemy import ForeignKey, JSON, String, UniqueConstraint, select, update
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base, get_db, now, uid
from .models import Floor, Robot, User
from .contracts import DeviceHealthTelemetry
from .security import admin, integrator, scope
from .services import audit

CapabilityV2 = Literal['device_telemetry','lidar_scan','localization_report','passive_ai','passive_evidence','mapping_telemetry']
router=APIRouter(prefix='/api/v2',tags=['Explicit passive integration authority'])

class IntegrationDeviceBindingV2(Base):
    __tablename__='integration_device_bindings_v2'
    id:Mapped[str]=mapped_column(String(100),primary_key=True,default=lambda:uid('BIND-'))
    property_id:Mapped[str]=mapped_column(ForeignKey('properties.id'),index=True)
    robot_id:Mapped[str]=mapped_column(ForeignKey('robots.id'),index=True)
    device_id:Mapped[str]=mapped_column(String(100),unique=True)
    integration_user_id:Mapped[str]=mapped_column(ForeignKey('users.id'))
    capabilities:Mapped[list]=mapped_column(JSON)
    active:Mapped[bool]=mapped_column(default=True)
    expires_at:Mapped[str]=mapped_column(String(40))
    created_by:Mapped[str]=mapped_column(ForeignKey('users.id'))
    created_at:Mapped[str]=mapped_column(String(40),default=now)
    updated_at:Mapped[str]=mapped_column(String(40),default=now)
    revision:Mapped[int]=mapped_column(default=1)

class BindingInputV2(BaseModel):
    model_config=ConfigDict(extra='forbid')
    schema_version:Literal['2.0']='2.0'
    property_id:str=Field(min_length=1,max_length=100)
    robot_id:str=Field(min_length=1,max_length=100)
    device_id:str=Field(min_length=1,max_length=100,pattern=r'^[A-Za-z0-9_.:-]+$')
    integration_user_id:str=Field(min_length=1,max_length=100)
    capabilities:list[CapabilityV2]=Field(min_length=1,max_length=6)
    expires_at:AwareDatetime
    reason:str=Field(min_length=12,max_length=2000)
    @model_validator(mode='after')
    def bounded(self):
        if len(set(self.capabilities))!=len(self.capabilities):raise ValueError('Duplicate capability')
        return self

class BindingUpdateV2(BaseModel):
    model_config=ConfigDict(extra='forbid')
    revision:int=Field(ge=1,strict=True)
    capabilities:list[CapabilityV2]=Field(min_length=1,max_length=6)
    active:StrictBool
    expires_at:AwareDatetime
    reason:str=Field(min_length=12,max_length=2000)


def inventory(db,property_id,robot_id):
    robot=db.get(Robot,robot_id)
    floor=db.get(Floor,robot.floor_id) if robot else None
    if not robot or robot.property_id!=property_id or not floor or floor.property_id!=property_id:
        raise HTTPException(422,'Register the actual robot and matching property floor before binding a device')
    if robot.source!='physical':
        raise HTTPException(422,'Passive hardware publishing requires registered physical inventory; recorded or simulated robots cannot be bound')
    return robot


def integration_device(db,user,property_id,robot_id,device_id,capability):
    if not user or not user.active or user.role!='integration':raise HTTPException(403,'Dedicated active integration identity required')
    scope(db,user,property_id)
    binding=db.scalar(select(IntegrationDeviceBindingV2).where(IntegrationDeviceBindingV2.device_id==device_id))
    if (not binding or binding.property_id!=property_id or binding.robot_id!=robot_id or
        binding.integration_user_id!=user.id or not binding.active or binding.expires_at<=now() or capability not in binding.capabilities):
        raise HTTPException(403,'Explicit active device capability binding required')
    inventory(db,property_id,robot_id)
    return binding


def expiry(value):
    value=value.astimezone(timezone.utc)
    if not datetime.now(timezone.utc)<value<=datetime.now(timezone.utc)+timedelta(days=30):
        raise HTTPException(422,'Device authority must expire in the next 30 days')
    return value.isoformat()


def view(binding):
    return {key:getattr(binding,key) for key in ['id','property_id','robot_id','device_id','integration_user_id','capabilities','active','expires_at','created_at','updated_at','revision']}

@router.get('/admin/integration-bindings')
def bindings(property_id:str=Query(min_length=1,max_length=100),user=Depends(admin),db=Depends(get_db)):
    scope(db,user,property_id)
    return {'schema_version':'2.0','bindings':[view(b) for b in db.scalars(select(IntegrationDeviceBindingV2).where(IntegrationDeviceBindingV2.property_id==property_id))],'physical_execution_enabled':False}

@router.post('/admin/integration-bindings',status_code=201)
def create_binding(data:BindingInputV2,user=Depends(admin),db=Depends(get_db)):
    scope(db,user,data.property_id);inventory(db,data.property_id,data.robot_id)
    principal=db.get(User,data.integration_user_id)
    if not principal or not principal.active or principal.role!='integration':raise HTTPException(422,'Select a dedicated active integration identity')
    scope(db,principal,data.property_id)
    if db.scalar(select(IntegrationDeviceBindingV2).where(IntegrationDeviceBindingV2.device_id==data.device_id)):
        raise HTTPException(409,'Device already has a binding; use its revision-protected update')
    from .device_telemetry import TelemetryDevice
    old=db.get(TelemetryDevice,data.device_id)
    if old and (old.robot_id!=data.robot_id or old.property_id!=data.property_id or old.registered_by!=principal.id):
        raise HTTPException(409,'Existing device telemetry binding differs; no identity was transferred')
    binding=IntegrationDeviceBindingV2(property_id=data.property_id,robot_id=data.robot_id,device_id=data.device_id,
        integration_user_id=principal.id,capabilities=sorted(set(data.capabilities)),active=True,expires_at=expiry(data.expires_at),created_by=user.id)
    db.add(binding);db.flush()
    audit(db,data.property_id,user.id,'integration.v2.binding_created',binding.id,{'reason':data.reason,'capabilities':binding.capabilities})
    return view(binding)

@router.put('/admin/integration-bindings/{binding_id}')
def change_binding(binding_id:str,data:BindingUpdateV2,user=Depends(admin),db=Depends(get_db)):
    binding=db.get(IntegrationDeviceBindingV2,binding_id)
    if not binding:raise HTTPException(404,'Binding not found')
    scope(db,user,binding.property_id)
    # Re-enabling authority must still refer to actual physical inventory.
    # Revocation remains available even if the inventory has since changed.
    if data.active:inventory(db,binding.property_id,binding.robot_id)
    if len(set(data.capabilities))!=len(data.capabilities):raise HTTPException(422,'Duplicate capability')
    values={'capabilities':sorted(data.capabilities),'active':data.active,'expires_at':expiry(data.expires_at),'updated_at':now(),'revision':data.revision+1}
    changed=db.execute(update(IntegrationDeviceBindingV2).where(IntegrationDeviceBindingV2.id==binding_id,IntegrationDeviceBindingV2.revision==data.revision).values(**values))
    if changed.rowcount!=1:raise HTTPException(409,'Binding changed; refresh its revision')
    db.flush();db.refresh(binding)
    audit(db,binding.property_id,user.id,'integration.v2.binding_updated',binding.id,{'reason':data.reason,'active':binding.active,'capabilities':binding.capabilities})
    return view(binding)

@router.post('/integrations/device-telemetry',status_code=201)
def telemetry_v2(data:DeviceHealthTelemetry,user=Depends(integrator),db=Depends(get_db)):
    integration_device(db,user,data.property_id,data.robot_id,data.device_id,'device_telemetry')
    from .device_telemetry import ingest_device_telemetry
    return ingest_device_telemetry(data,user,db)
