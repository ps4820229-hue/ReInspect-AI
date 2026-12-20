"""Known physical assets awaiting spatial registration; never operational authority."""
from typing import Literal
from ipaddress import IPv4Address
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from .db import get_db, now
from .models import ManagementRecord, Robot, User, Property
from .security import admin, current_user, scope
from .services import audit

router=APIRouter(prefix='/api/v2',tags=['Uncommissioned physical inventory v2'])
KIND='physical_inventory_v2'

class HardwareRegistrationV2(BaseModel):
    model_config=ConfigDict(extra='forbid')
    schema_version:Literal['2.0']='2.0'
    property_id:str=Field(min_length=1,max_length=100)
    identifier:str=Field(min_length=2,max_length=100,pattern=r'^[A-Za-z0-9_.:-]+$')
    device_id:str=Field(min_length=2,max_length=100,pattern=r'^[A-Za-z0-9_.:-]+$')
    integration_user_id:str=Field(min_length=1,max_length=100)
    name:str=Field(min_length=2,max_length=160)
    compute:str=Field(min_length=2,max_length=160)
    camera:str=Field(min_length=2,max_length=160)
    reported_ipv4:IPv4Address|None=None
    reason:str=Field(min_length=12,max_length=2000)


def asset_view(row):
    p=row.payload
    return {**p,'inventory_record_id':row.id,'registered_at':row.created_at,
            'floor_id':None,'map_id':None,'map_revision':None,'checkpoint_id':None,
            'location':None,'camera_orientation':'UNKNOWN','operational_robot_id':None,
            'registration_state':'awaiting_spatial_registration','data_source':'physical',
            'network_address_provenance':'owner_reported','network_connection_verified':False,
            'publishing_capabilities':[],'device_binding_id':None,
            'camera_policy':{'enabled':False,'evidence_enabled':False,'overlay_enabled':False,'revision':0,'privacy_revision':None},
            'viewer_grants':[],'inspection_session_id':None,
            'physical_execution_enabled':False,'navigation_enabled':False}

@router.get('/hardware-inventory')
def hardware_inventory(property_id:str=Query(min_length=1,max_length=100),user=Depends(current_user),db=Depends(get_db)):
    if user.role not in ('admin','manager'):raise HTTPException(403,'Administrator or manager permission required')
    scope(db,user,property_id)
    rows=db.scalars(select(ManagementRecord).where(ManagementRecord.property_id==property_id,ManagementRecord.kind==KIND).order_by(ManagementRecord.created_at))
    assets=[]
    for row in rows:
        registered=db.get(Robot,row.subject_id)
        # Once the same property has completed legacy spatial registration,
        # its fleet record is authoritative. Retain the staging/audit history
        # without continuing to show a contradictory "unassigned" card. A
        # different property's row is never exposed or treated as promotion.
        if registered and registered.property_id==row.property_id:continue
        assets.append(asset_view(row))
    return {'schema_version':'2.0','assets':assets,'physical_execution_enabled':False}

@router.post('/admin/hardware-inventory',status_code=201)
def register_hardware(data:HardwareRegistrationV2,user=Depends(admin),db=Depends(get_db)):
    scope(db,user,data.property_id)
    principal=db.get(User,data.integration_user_id)
    if not principal or not principal.active or principal.role!='integration':raise HTTPException(422,'Dedicated active integration identity required')
    scope(db,principal,data.property_id)
    # Device/asset identifiers are global across staging records, whereas the
    # legacy management-record unique key is property-local. Serialize this
    # rare operator write before reading conflicts so two requests cannot both
    # stage one device under different identifiers/properties. Authentication
    # and scope validation above have no write side effects. SQLite SELECTs do
    # not begin a native transaction in this application's pysqlite settings;
    # an existing write transaction already holds the required writer lock.
    connection=db.connection()
    if connection.dialect.name=='sqlite':
        if not connection.connection.driver_connection.in_transaction:
            connection.exec_driver_sql('BEGIN IMMEDIATE')
    else:
        # On row-locking relational backends, lock the existing property rows
        # in stable order for the equivalent rare global registration section.
        db.execute(select(Property.id).order_by(Property.id).with_for_update()).all()
    from .integration_access_v2 import IntegrationDeviceBindingV2
    from .device_telemetry import TelemetryDevice
    if db.get(Robot,data.identifier) or db.get(TelemetryDevice,data.device_id) or db.scalar(select(IntegrationDeviceBindingV2).where(IntegrationDeviceBindingV2.device_id==data.device_id)):
        raise HTTPException(409,'Existing operational inventory/device identity cannot be replaced by staging')
    payload=data.model_dump(mode='json',exclude={'reason'});payload['registered_by']=user.id
    # Compare all properties: staging must never silently reassign an identifier.
    for row in db.scalars(select(ManagementRecord).where(ManagementRecord.kind==KIND)):
        if row.subject_id==data.identifier or row.payload.get('device_id')==data.device_id:
            if row.property_id==data.property_id and row.subject_id==data.identifier and row.payload==payload:
                return {'created':False,'asset':asset_view(row)}
            raise HTTPException(409,'Physical inventory or device identifier already registered')
    row=ManagementRecord(property_id=data.property_id,kind=KIND,subject_id=data.identifier,payload=payload,updated_at=now())
    db.add(row);db.flush()
    audit(db,data.property_id,user.id,'integration.v2.physical_asset_registered',row.id,{'identifier':data.identifier,'device_id':data.device_id,'reason':data.reason,'publishing_authorized':False})
    return {'created':True,'asset':asset_view(row)}
