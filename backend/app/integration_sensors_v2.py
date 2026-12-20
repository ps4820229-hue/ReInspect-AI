"""Bounded, inbound-only sensor reports. No motor, map or pose state is mutated."""
import hashlib
import json
import math
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from fastapi.routing import APIRoute
from pydantic import AwareDatetime, Field, model_validator
from sqlalchemy import BigInteger, ForeignKey, Index, Integer, JSON, String, UniqueConstraint, select, update
from sqlalchemy.orm import Mapped, mapped_column

from .contracts import Contract, Pose
from .db import Base, get_db, now, uid
from .models import Floor, Robot
from .security import current_user, integrator, record

FRESH_SECONDS = 5
MAX_AGE_SECONDS = 60
MAX_FUTURE_SECONDS = 5
MAX_BODY_BYTES = 128 * 1024
PAYLOAD_HISTORY = 64


class BoundedSensorRoute(APIRoute):
    """Bound chunked and declared bodies before FastAPI parses JSON."""
    def get_route_handler(self):
        original = super().get_route_handler()
        async def bounded(request: Request):
            if request.method == 'POST':
                try:
                    advertised = int(request.headers.get('content-length', '0'))
                except ValueError:
                    raise HTTPException(400, 'Invalid Content-Length')
                if advertised < 0:
                    raise HTTPException(400, 'Invalid Content-Length')
                if advertised > MAX_BODY_BYTES:
                    raise HTTPException(413, 'Sensor request exceeds 128 KiB')
                body = bytearray()
                async for chunk in request.stream():
                    if len(body)+len(chunk) > MAX_BODY_BYTES:
                        raise HTTPException(413, 'Sensor request exceeds 128 KiB')
                    body.extend(chunk)
                # Populate Starlette's body cache after
                # bounded acquisition; the standard parser reads this once.
                request._body = bytes(body)
            return await original(request)
        return bounded


router = APIRouter(prefix='/api/v2', tags=['Passive sensor integration v2'], route_class=BoundedSensorRoute)


class SensorIdentity(Contract):
    schema_version: Literal['2.0'] = '2.0'
    property_id: str = Field(min_length=1, max_length=100)
    robot_id: str = Field(min_length=1, max_length=100)
    device_id: str = Field(min_length=1, max_length=100, pattern=r'^[A-Za-z0-9_.:-]+$')
    event_id: str = Field(min_length=3, max_length=100, pattern=r'^[A-Za-z0-9_.:-]+$')
    boot_id: str = Field(min_length=8, max_length=100, pattern=r'^[A-Za-z0-9_.:-]+$')
    sequence: int = Field(ge=0, le=9007199254740991, strict=True)
    captured_at: AwareDatetime
    timestamp_basis: Literal['synchronized_utc', 'device_utc_unverified']
    clock_uncertainty_ms: float | None = Field(default=None, ge=0, le=60000, strict=True)
    data_source: Literal['physical'] = 'physical'

    @model_validator(mode='after')
    def synchronization_claim(self):
        if self.timestamp_basis == 'synchronized_utc' and self.clock_uncertainty_ms is None:
            raise ValueError('Synchronized timestamps require measured clock_uncertainty_ms')
        return self


class RawLidarScan(SensorIdentity):
    """Polar ranges in the actual sensor frame, never map-aligned points."""
    coordinate_frame: Literal['laser'] = 'laser'
    frame_id: str = Field(min_length=1, max_length=100, pattern=r'^[A-Za-z0-9_./:-]+$')
    angle_min_rad: float = Field(ge=-2*math.pi, le=2*math.pi, strict=True)
    angle_increment_rad: float = Field(gt=0, le=2*math.pi, strict=True)
    range_min_m: float = Field(ge=0, le=1000, strict=True)
    range_max_m: float = Field(gt=0, le=1000, strict=True)
    ranges_m: list[float | None] = Field(min_length=1, max_length=4096)
    scan_rate_hz: float | None = Field(default=None, gt=0, le=100, strict=True)
    scan_duration_ms: float | None = Field(default=None, ge=0, le=10000, strict=True)

    @model_validator(mode='before')
    @classmethod
    def strict_ranges(cls, value):
        if isinstance(value, dict) and isinstance(value.get('ranges_m'), list):
            if any(v is not None and (type(v) not in (int, float) or not math.isfinite(v)) for v in value['ranges_m']):
                raise ValueError('Ranges must be finite JSON numbers or null, never NaN/Infinity or booleans')
        return value

    @model_validator(mode='after')
    def scan_geometry(self):
        if self.frame_id.strip('/').lower() in ('map', 'odom', 'base_link', 'base_footprint'):
            raise ValueError('frame_id must identify the real laser frame')
        if self.range_min_m >= self.range_max_m:
            raise ValueError('range_min_m must be smaller than range_max_m')
        if self.angle_increment_rad * (len(self.ranges_m)-1) > 2*math.pi+0.0001:
            raise ValueError('Scan angular span cannot exceed one revolution')
        if any(v is not None and not self.range_min_m <= v <= self.range_max_m for v in self.ranges_m):
            raise ValueError('Out-of-range or invalid samples must be represented by null')
        return self


class LocalizationReport(SensorIdentity):
    """A publisher report only; it is not server-verified TF or commissioning."""
    frame_id: Literal['map'] = 'map'
    floor_id: str = Field(min_length=1, max_length=100)
    map_id: str = Field(min_length=1, max_length=100)
    map_revision: str = Field(min_length=1, max_length=40)
    localization_state: Literal['localized', 'localizing', 'lost', 'unavailable']
    pose: Pose | None = None
    transform_status: Literal['reported_verified', 'unverified', 'unknown'] = 'unknown'
    transform_id: str | None = Field(default=None, min_length=1, max_length=100)
    calibration_id: str | None = Field(default=None, min_length=1, max_length=100)

    @model_validator(mode='after')
    def transform_reference(self):
        if self.transform_status == 'reported_verified' and not (self.transform_id and self.calibration_id):
            raise ValueError('A reported transform verification needs transform and calibration identifiers')
        if self.pose is not None and self.localization_state != 'localized':
            raise ValueError('Only a localized report can carry a map-frame pose')
        return self


class SensorStreamV2(Base):
    __tablename__ = 'integration_sensor_streams_v2'
    id: Mapped[str] = mapped_column(String(100), primary_key=True, default=lambda: uid('SENSOR-'))
    property_id: Mapped[str] = mapped_column(ForeignKey('properties.id'), index=True)
    robot_id: Mapped[str] = mapped_column(ForeignKey('robots.id'), index=True)
    device_id: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(30))
    boot_id: Mapped[str] = mapped_column(String(100))
    sequence: Mapped[int] = mapped_column(BigInteger)
    captured_at: Mapped[str] = mapped_column(String(40))
    received_at: Mapped[str] = mapped_column(String(40))
    revision: Mapped[int] = mapped_column(Integer, default=1)
    __table_args__ = (UniqueConstraint('device_id', 'kind', name='uq_sensor_stream_v2'),)


class SensorBootV2(Base):
    __tablename__ = 'integration_sensor_boots_v2'
    id: Mapped[str] = mapped_column(String(100), primary_key=True, default=lambda: uid('BOOT-'))
    stream_id: Mapped[str] = mapped_column(ForeignKey('integration_sensor_streams_v2.id'), index=True)
    boot_id: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[str] = mapped_column(String(40), default=now)
    __table_args__ = (UniqueConstraint('stream_id', 'boot_id', name='uq_sensor_boot_v2'),)


class SensorPacketV2(Base):
    __tablename__ = 'integration_sensor_packets_v2'
    id: Mapped[str] = mapped_column(String(100), primary_key=True, default=lambda: uid('PACKET-'))
    stream_id: Mapped[str] = mapped_column(ForeignKey('integration_sensor_streams_v2.id'), index=True)
    event_id: Mapped[str] = mapped_column(String(100))
    boot_id: Mapped[str] = mapped_column(String(100))
    sequence: Mapped[int] = mapped_column(BigInteger)
    captured_at: Mapped[str] = mapped_column(String(40))
    received_at: Mapped[str] = mapped_column(String(40))
    received_by: Mapped[str] = mapped_column(ForeignKey('users.id'))
    fingerprint: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict | None] = mapped_column(JSON(none_as_null=True), nullable=True)
    reception_rate_hz: Mapped[float | None] = mapped_column(nullable=True)
    __table_args__ = (UniqueConstraint('stream_id', 'event_id', name='uq_sensor_event_v2'),
                     UniqueConstraint('stream_id', 'boot_id', 'sequence', name='uq_sensor_sequence_v2'),
                     Index('ix_sensor_packet_recent_v2', 'stream_id', 'received_at'))


def parse_time(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))


def packet_view(stream, row, at=None):
    at = at or datetime.now(timezone.utc)
    payload = row.payload
    receipt_age = max(0, (at-parse_time(row.received_at)).total_seconds())
    age = (at-parse_time(row.captured_at)).total_seconds()
    clock_verified = bool(payload and payload['timestamp_basis'] == 'synchronized_utc' and
                          payload.get('clock_uncertainty_ms') is not None and payload['clock_uncertainty_ms'] <= 1000)
    fresh = bool(payload and clock_verified and -1 <= age <= FRESH_SECONDS and receipt_age <= FRESH_SECONDS)
    return {'id': row.id, 'property_id': stream.property_id, 'robot_id': stream.robot_id,
            'device_id': stream.device_id, 'kind': stream.kind, 'event_id': row.event_id,
            'boot_id': row.boot_id, 'sequence': row.sequence, 'captured_at': row.captured_at,
            'received_at': row.received_at, 'evaluated_at': at.isoformat(),
            'freshness': 'fresh' if fresh else 'unverified_clock' if not clock_verified else 'stale',
            'capture_age_seconds': round(age, 3) if clock_verified else None,
            'receipt_age_seconds': round(receipt_age, 3), 'reception_rate_hz': row.reception_rate_hz,
            'freshness_threshold_seconds': FRESH_SECONDS, 'payload': payload,
            'map_alignment_verified': False, 'physical_execution_enabled': False}


def ingest(db, user, data, kind):
    from .integration_access_v2 import integration_device
    integration_device(db, user, data.property_id, data.robot_id, data.device_id,
                       'lidar_scan' if kind == 'lidar' else 'localization_report')
    robot = db.get(Robot, data.robot_id)
    floor = db.get(Floor, robot.floor_id) if robot else None
    if not robot or not floor or robot.property_id != data.property_id or floor.property_id != data.property_id:
        raise HTTPException(422, 'Registered robot floor and property must match')
    if kind == 'localization' and (data.floor_id != floor.id or data.map_id != floor.map_id or data.map_revision != floor.map_revision):
        raise HTTPException(409, 'Localization references do not match the current robot floor map revision')
    payload = data.model_dump(mode='json')
    payload['captured_at'] = data.captured_at.astimezone(timezone.utc).isoformat()
    fingerprint = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    stream = db.scalar(select(SensorStreamV2).where(SensorStreamV2.device_id == data.device_id, SensorStreamV2.kind == kind))
    if stream and (stream.property_id != data.property_id or stream.robot_id != data.robot_id):
        raise HTTPException(409, 'Sensor stream is bound to another robot')
    existing = db.scalar(select(SensorPacketV2).where(SensorPacketV2.stream_id == stream.id, SensorPacketV2.event_id == data.event_id)) if stream else None
    if existing:
        if existing.fingerprint != fingerprint:
            raise HTTPException(409, 'Sensor event identifier reused with different content')
        return {'created': False, 'sensor': packet_view(stream, existing)}
    at = datetime.now(timezone.utc)
    age = (at-data.captured_at).total_seconds()
    if age < -MAX_FUTURE_SECONDS or age > MAX_AGE_SECONDS:
        raise HTTPException(422, 'Sensor capture is future-dated or older than 60 seconds')
    reception_rate = None
    if stream:
        interval = (at-parse_time(stream.received_at)).total_seconds()
        if interval < (0.1 if kind == 'lidar' else 0.2):
            raise HTTPException(429, 'Sensor receiving rate exceeded; send LiDAR at <=10 Hz and localization at <=5 Hz')
        reception_rate = round(1/interval, 3)
        if data.boot_id == stream.boot_id:
            if data.sequence <= stream.sequence:
                raise HTTPException(409, 'Sensor sequence must increase within the active boot')
        elif db.scalar(select(SensorBootV2.id).where(SensorBootV2.stream_id == stream.id, SensorBootV2.boot_id == data.boot_id)):
            raise HTTPException(409, 'Retired boot identifiers cannot be replayed')
        if data.captured_at < parse_time(stream.captured_at):
            raise HTTPException(409, 'Sensor capture timestamp moved backwards')
        changed = db.execute(update(SensorStreamV2).where(SensorStreamV2.id == stream.id, SensorStreamV2.revision == stream.revision)
            .values(boot_id=data.boot_id, sequence=data.sequence, captured_at=payload['captured_at'], received_at=at.isoformat(), revision=stream.revision+1), execution_options={'synchronize_session': False})
        if changed.rowcount != 1:
            raise HTTPException(409, 'Concurrent sensor update; retry with a newer sample')
        if data.boot_id != stream.boot_id:
            db.add(SensorBootV2(stream_id=stream.id, boot_id=data.boot_id))
        db.refresh(stream)
    else:
        stream = SensorStreamV2(property_id=data.property_id, robot_id=data.robot_id, device_id=data.device_id,
                                kind=kind, boot_id=data.boot_id, sequence=data.sequence, captured_at=payload['captured_at'], received_at=at.isoformat())
        db.add(stream); db.flush()
        db.add(SensorBootV2(stream_id=stream.id, boot_id=data.boot_id))
    row = SensorPacketV2(stream_id=stream.id, event_id=data.event_id, boot_id=data.boot_id, sequence=data.sequence,
                         captured_at=payload['captured_at'], received_at=at.isoformat(), received_by=user.id,
                         fingerprint=fingerprint, payload=payload, reception_rate_hz=reception_rate)
    db.add(row); db.flush()
    # Preserve compact replay receipts; expire bulk arrays beyond the last 64.
    old_ids = list(db.scalars(select(SensorPacketV2.id).where(SensorPacketV2.stream_id == stream.id, SensorPacketV2.payload.is_not(None))
                   .order_by(SensorPacketV2.received_at.desc(), SensorPacketV2.id.desc()).offset(PAYLOAD_HISTORY)))
    if old_ids:
        db.execute(update(SensorPacketV2).where(SensorPacketV2.id.in_(old_ids), SensorPacketV2.payload.is_not(None)).values(payload=None))
    return {'created': True, 'sensor': packet_view(stream, row, at)}


@router.post('/integrations/lidar-scans', status_code=201)
def receive_lidar(data: RawLidarScan, user=Depends(integrator), db=Depends(get_db)):
    from .lidar_viewing import require_publishing_demand
    require_publishing_demand(db, user, data.property_id, data.robot_id, data.device_id)
    return ingest(db, user, data, 'lidar')


class OnDemandRawLidarScan(RawLidarScan):
    schema_version: Literal['2.1'] = '2.1'
    demand_id: str = Field(min_length=8, max_length=100)


@router.post('/integrations/lidar-scans/on-demand', status_code=201)
def receive_on_demand_lidar(data: OnDemandRawLidarScan, user=Depends(integrator), db=Depends(get_db)):
    from .lidar_viewing import require_publishing_demand
    require_publishing_demand(db, user, data.property_id, data.robot_id, data.device_id,
                              demand_id=data.demand_id, version='2.1')
    # Demand authorization is ephemeral control metadata, never part of a scan.
    scan = RawLidarScan.model_validate({**data.model_dump(exclude={'demand_id'}), 'schema_version': '2.0'})
    return {'schema_version': '2.1', **ingest(db, user, scan, 'lidar')}


@router.post('/integrations/localization-reports', status_code=201)
def receive_localization(data: LocalizationReport, user=Depends(integrator), db=Depends(get_db)):
    return ingest(db, user, data, 'localization')


@router.get('/robots/{robot_id}/sensors/{kind}')
def sensor_status(robot_id: str, kind: Literal['lidar', 'localization'], request: Request, response: Response,
                  viewing_session_id: str | None = Header(default=None, alias='X-ReInspect-Lidar-Session'),
                  user=Depends(current_user), db=Depends(get_db)):
    if user.role not in ('admin', 'manager'):
        raise HTTPException(403, 'Administrator or manager permission required')
    robot = record(db, Robot, robot_id, user)
    if kind == 'lidar':
        from .lidar_viewing import require_viewing
        viewing = require_viewing(db, request, robot, user, viewing_session_id)
    response.headers['Cache-Control'] = 'no-store'
    return sensor_snapshot(db, robot, kind, not_before=viewing.payload['started_at'] if kind == 'lidar' else None)


def sensor_snapshot(db, robot, kind, not_before=None):
    devices = []
    for stream in db.scalars(select(SensorStreamV2).where(SensorStreamV2.robot_id == robot.id, SensorStreamV2.kind == kind)):
        row = db.scalar(select(SensorPacketV2).where(SensorPacketV2.stream_id == stream.id).order_by(SensorPacketV2.received_at.desc()).limit(1))
        if row and (not not_before or parse_time(row.received_at) >= parse_time(not_before)):
            devices.append(packet_view(stream, row))
    return {'robot_id': robot.id, 'property_id': robot.property_id, 'kind': kind, 'devices': devices,
            'map_alignment_verified': False, 'physical_execution_enabled': False}
