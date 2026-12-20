"""Inbound-only health integration. This module opens no hardware connections."""
import hashlib
import json
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import ForeignKey, Index, JSON, String, UniqueConstraint, func, select
from sqlalchemy.orm import Mapped, mapped_column
from .contracts import DeviceHealthTelemetry
from .db import Base, get_db, now, uid
from .models import Floor, Robot
from .security import integrator, manager, record, scope

router=APIRouter(prefix='/api/v1',tags=['Read-only device telemetry'])
HEARTBEAT_FRESH_SECONDS=60
MEASUREMENT_FRESH_SECONDS=15
MAX_CLOCK_SKEW_SECONDS=30
MAX_REPORT_AGE_SECONDS=86400

class TelemetryDevice(Base):
    """The first authorized report binds an identifier to one registered robot."""
    __tablename__='telemetry_devices'
    id: Mapped[str]=mapped_column(String(100),primary_key=True)
    property_id: Mapped[str]=mapped_column(ForeignKey('properties.id'),index=True)
    robot_id: Mapped[str]=mapped_column(ForeignKey('robots.id'),index=True)
    registered_by: Mapped[str]=mapped_column(ForeignKey('users.id'))
    created_at: Mapped[str]=mapped_column(String(40),default=now)

class DeviceTelemetryReading(Base):
    __tablename__='device_telemetry_readings'
    id: Mapped[str]=mapped_column(String(100),primary_key=True,default=lambda:uid('HEALTH-'))
    property_id: Mapped[str]=mapped_column(ForeignKey('properties.id'),index=True)
    robot_id: Mapped[str]=mapped_column(ForeignKey('robots.id'),index=True)
    device_id: Mapped[str]=mapped_column(ForeignKey('telemetry_devices.id'),index=True)
    event_id: Mapped[str]=mapped_column(String(100))
    heartbeat_at: Mapped[str]=mapped_column(String(40),index=True)
    received_at: Mapped[str]=mapped_column(String(40),default=now)
    received_by: Mapped[str]=mapped_column(ForeignKey('users.id'))
    payload: Mapped[dict]=mapped_column(JSON)
    payload_fingerprint: Mapped[str]=mapped_column(String(64))
    __table_args__=(UniqueConstraint('device_id','event_id',name='uq_device_telemetry_event'),
                    Index('ix_device_health_latest','robot_id','device_id','heartbeat_at','received_at'))

def _datetime(value):
    return datetime.fromisoformat(value.replace('Z','+00:00')) if isinstance(value,str) else value

def _freshness(value,at,threshold=HEARTBEAT_FRESH_SECONDS):
    if value is None:return 'unknown'
    age=(at-_datetime(value)).total_seconds()
    return 'fresh' if -MAX_CLOCK_SKEW_SECONDS<=age<=threshold else 'stale'

def reading_view(row,at=None):
    at=at or datetime.now(timezone.utc)
    p=row.payload
    heartbeat=_freshness(p['heartbeat_at'],at)
    freshness={'heartbeat':heartbeat}
    freshness['lidar_scan']=_freshness(p.get('lidar_last_scan_at'),at,MEASUREMENT_FRESH_SECONDS)
    freshness['camera_frame']=_freshness(p.get('camera_last_frame_at'),at,MEASUREMENT_FRESH_SECONDS)
    freshness['ai_inference']=_freshness(p.get('ai_last_inference_at'),at,HEARTBEAT_FRESH_SECONDS)
    freshness['battery']=_freshness(p.get('battery_measured_at'),at,HEARTBEAT_FRESH_SECONDS)
    freshness['localization']=_freshness(p.get('localization_at'),at,MEASUREMENT_FRESH_SECONDS)
    def connected(key):
        return 'unknown' if p.get(key) is None else ('stale' if heartbeat!='fresh' else 'online' if p[key] else 'offline')
    states={key:connected(field) for key,field in [('lidar','lidar_connected'),('camera','camera_connected'),('controller','arduino_connected')]}
    # A connected driver and a stream that is producing data are different facts.
    # Preserve both; a driver connection alone never proves fresh scans/frames.
    ai=p.get('ai_service_health')
    states['ai']='unknown' if ai is None else 'stale' if heartbeat!='fresh' else 'online' if ai=='healthy' else 'degraded' if ai in ['degraded','starting'] else 'offline'
    loc=p.get('localization_state')
    states['navigation']='unknown' if loc is None else 'stale' if heartbeat!='fresh' or freshness['localization']=='stale' else 'unknown' if freshness['localization']=='unknown' else 'online' if loc=='localized' else 'degraded' if loc=='localizing' else 'offline'
    known_battery=any(p.get(key) is not None for key in ['battery_percent','battery_voltage_v','battery_current_a','battery_charging'])
    states['battery']='unknown' if not known_battery or freshness['battery']=='unknown' else 'online' if heartbeat=='fresh' and freshness['battery']=='fresh' else 'stale'
    return {**p,'id':row.id,'received_at':row.received_at,'evaluated_at':at.isoformat(),
            'heartbeat_age_seconds':round(max(0,(at-_datetime(p['heartbeat_at'])).total_seconds()),3),
            'connection_freshness':freshness,'component_status':states,
            'connection':'online' if heartbeat=='fresh' else 'stale',
            'freshness_thresholds_seconds':{'heartbeat':HEARTBEAT_FRESH_SECONDS,'stream_and_localization':MEASUREMENT_FRESH_SECONDS},
            'current_ai_inspection_fps':p.get('ai_inspection_fps') if heartbeat=='fresh' and freshness['ai_inference']=='fresh' else None,
            'physical_execution_enabled':False}

def latest_readings(db,robot_id):
    ranked=select(DeviceTelemetryReading.id,func.row_number().over(
        partition_by=DeviceTelemetryReading.device_id,
        order_by=(DeviceTelemetryReading.heartbeat_at.desc(),DeviceTelemetryReading.received_at.desc(),DeviceTelemetryReading.id.desc())).label('position')
    ).where(DeviceTelemetryReading.robot_id==robot_id).subquery()
    return list(db.scalars(select(DeviceTelemetryReading).join(ranked,ranked.c.id==DeviceTelemetryReading.id)
                           .where(ranked.c.position==1).order_by(DeviceTelemetryReading.heartbeat_at.desc())))

def robot_device_health(db,robot_id,at=None):
    return [reading_view(row,at) for row in latest_readings(db,robot_id)]

@router.post('/integrations/device-telemetry',status_code=201)
def ingest_device_telemetry(data:DeviceHealthTelemetry,user=Depends(integrator),db=Depends(get_db)):
    scope(db,user,data.property_id)
    robot=db.get(Robot,data.robot_id)
    if not robot or robot.property_id!=data.property_id:raise HTTPException(422,'Unknown or mismatched robot / property')
    floor=db.get(Floor,robot.floor_id)
    if not floor or floor.property_id!=data.property_id:raise HTTPException(422,'The registered robot floor does not match its property')
    if data.map_id is not None and (data.map_id!=floor.map_id or data.map_revision!=floor.map_revision):
        raise HTTPException(422,'Map identifier and revision must match the registered robot floor')
    # Canonical timestamps make retries independent of equivalent UTC offsets.
    payload=data.model_dump(mode='json')
    # Omitted nullable additions must not change the canonical fingerprint of
    # an existing v1 event when an older client retries it after an upgrade.
    if 'ai_inspection_fps' not in data.model_fields_set:
        payload.pop('ai_inspection_fps',None)
    for key in ['heartbeat_at','lidar_last_scan_at','camera_last_frame_at','ai_last_inference_at','battery_measured_at','localization_at']:
        value=getattr(data,key)
        if value is not None:payload[key]=value.astimezone(timezone.utc).isoformat()
    digest=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    device=db.get(TelemetryDevice,data.device_id)
    if device and (device.property_id!=data.property_id or device.robot_id!=data.robot_id):
        raise HTTPException(409,'Device identifier is already bound to another robot')
    existing=db.scalar(select(DeviceTelemetryReading).where(DeviceTelemetryReading.device_id==data.device_id,DeviceTelemetryReading.event_id==data.event_id))
    if existing:
        if existing.payload_fingerprint!=digest:raise HTTPException(409,'Telemetry event identifier reused with different content')
        return {'id':existing.id,'created':False,'telemetry':reading_view(existing)}
    age=(datetime.now(timezone.utc)-data.heartbeat_at).total_seconds()
    if age < -MAX_CLOCK_SKEW_SECONDS or age>MAX_REPORT_AGE_SECONDS:
        raise HTTPException(422,'Heartbeat is future-dated or older than 24 hours')
    if not device:
        device=TelemetryDevice(id=data.device_id,property_id=data.property_id,robot_id=data.robot_id,registered_by=user.id)
        db.add(device);db.flush()
    row=DeviceTelemetryReading(property_id=data.property_id,robot_id=data.robot_id,device_id=data.device_id,event_id=data.event_id,
                               heartbeat_at=payload['heartbeat_at'],received_by=user.id,payload=payload,payload_fingerprint=digest)
    db.add(row);db.flush()
    # In particular: do not mutate Robot coordinates, operational status, battery,
    # Capability, Mission, source, map, or a commissioning approval.
    return {'id':row.id,'created':True,'telemetry':reading_view(row)}

@router.get('/robots/{robot_id}/device-health')
def get_device_health(robot_id:str,user=Depends(manager),db=Depends(get_db)):
    robot=record(db,Robot,robot_id,user)
    return {'robot_id':robot.id,'devices':robot_device_health(db,robot.id),'physical_execution_enabled':False}

def workspace_services(db,property_ids):
    """Latest real reports only. Empty dict preserves disconnected defaults."""
    robots=list(db.scalars(select(Robot).where(Robot.property_id.in_(property_ids))))
    reports=[view for robot in robots for view in robot_device_health(db,robot.id)]
    if not reports:return {}
    reports.sort(key=lambda p:p['heartbeat_at'],reverse=True)
    states={}
    for service in ['fleet','robot','camera','ai','lidar','controller','navigation','battery']:
        candidates=reports if service in ['fleet','robot'] else [r for r in reports if r['component_status'][service]!='unknown']
        if not candidates:continue
        # Most recent measured value; do not let a fresh packet whose sensor is
        # null erase a separately reporting sensor's actual measurement.
        view=candidates[0]
        status=view['connection'] if service in ['fleet','robot'] else view['component_status'][service]
        states[service]={'status':status,'last_seen':view['heartbeat_at'],'device_id':view['device_id'],
                         'robot_id':view['robot_id'],'data_source':view['data_source'],
                         'detail':('Read-only heartbeat' if service in ['fleet','robot'] else service.capitalize()+' health reported')+(' · stale' if status=='stale' else '')}
    return states
