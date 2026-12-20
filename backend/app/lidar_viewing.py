"""Explicit, expiring raw-LiDAR demand. Never acquires a sensor or operates a robot.

Metadata uses existing management_records. The v2.1 publisher contract is opt-in;
legacy v2 uploads still need an active viewer but cannot prove network silence.
"""
import asyncio
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictBool
from sqlalchemy import select, update

from .db import SessionLocal, get_db, now, uid
from .models import ManagementRecord, Membership, Robot, Session, User
from .security import admin, current_user, integrator, membership_access, properties, record, request_token, token_hash
from .services import audit

router = APIRouter(prefix='/api/v2', tags=['On-demand raw LiDAR v2.1'])
VIEWER_TTL = 30
ABSOLUTE_TTL = 600
PUBLISHER_TTL = 5
MAX_VIEWERS = 16


def at():
    return datetime.now(timezone.utc)


def date(value):
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00')) if isinstance(value, str) else value
        return parsed if parsed and parsed.tzinfo else None
    except (ValueError, AttributeError, TypeError):
        return None


def item(db, robot, kind, subject=None):
    return db.scalar(select(ManagementRecord).where(ManagementRecord.property_id == robot.property_id,
        ManagementRecord.kind == kind, ManagementRecord.subject_id == (subject or robot.id)))


def save(db, robot, kind, payload, subject=None):
    row = item(db, robot, kind, subject)
    if row is None:
        row = ManagementRecord(property_id=robot.property_id, kind=kind, subject_id=subject or robot.id)
        db.add(row)
    row.payload = payload
    row.updated_at = now()
    db.flush()
    return row


def viewer(user=Depends(current_user)):
    if user.role not in ('admin', 'manager'):
        raise HTTPException(403, 'Only authorized administrators and property managers may view raw LiDAR')
    return user


def grant_id(robot_id, user_id):
    return hashlib.sha256((robot_id + '\0' + user_id).encode()).hexdigest()


def eligibility(db, robot, user):
    if not user or not user.active or user.role not in ('admin', 'manager') or robot.property_id not in properties(db, user):
        return 'Property authorization revoked'
    if user.role == 'admin':
        return None
    grant = item(db, robot, 'lidar_grant', grant_id(robot.id, user.id))
    expires = date(grant.payload.get('expires_at')) if grant else None
    if not grant or not grant.payload.get('enabled') or not expires or expires <= at():
        return 'An explicit, unexpired raw LiDAR viewing grant is required'
    return None


def auth_session(db, request, user):
    token = request_token(request)
    session = db.scalar(select(Session).where(Session.user_id == user.id,
        Session.token_hash == token_hash(token), Session.expires_at > now())) if token else None
    if session is None:
        raise HTTPException(401, 'An active authentication session is required')
    return session


def patch(db, row, changes, *, active=True):
    """A heartbeat racing with close must never reopen a stopped viewing lease."""
    for _ in range(3):
        before = row.payload
        if active and before.get('status') != 'active':
            raise HTTPException(409, 'LiDAR viewing session is closed; select View live LiDAR to start again')
        changed = db.execute(update(ManagementRecord).where(ManagementRecord.id == row.id,
            ManagementRecord.payload == before).values(payload={**before, **changes}, updated_at=now())
            .execution_options(synchronize_session=False))
        db.expire(row)
        if changed.rowcount == 1:
            return
    raise HTTPException(409, 'LiDAR viewing session changed; retry the request')


def close(db, row, reason):
    if row.payload.get('status') != 'active':
        return
    user_id, robot_id = row.payload['user_id'], row.payload['robot_id']
    patch(db, row, {'status': 'closed', 'closed_at': now(), 'close_reason': reason})
    audit(db, row.property_id, user_id, 'lidar.view.closed', robot_id,
          {'session_id': row.subject_id, 'reason': reason})


def cleanup(db, robot_id=None):
    query = select(ManagementRecord).where(ManagementRecord.kind == 'lidar_view_session',
        ManagementRecord.payload['status'].as_string() == 'active')
    if robot_id:
        query = query.where(ManagementRecord.payload['robot_id'].as_string() == robot_id)
    rows = db.scalars(query)
    for row in rows:
        value = row.payload
        if value.get('status') != 'active' or (robot_id and value.get('robot_id') != robot_id):
            continue
        robot = db.get(Robot, value['robot_id'])
        user = db.get(User, value['user_id'])
        auth = db.get(Session, value['auth_session_id'])
        expiry = date(value.get('expires_at'))
        absolute = date(value.get('absolute_expires_at'))
        if not expiry or not absolute or min(expiry, absolute) <= at():
            reason = 'Viewing lease expired'
        elif not auth or auth.user_id != value['user_id'] or not date(auth.expires_at) or date(auth.expires_at) <= at():
            reason = 'Authentication session expired or logged out'
        elif not robot:
            reason = 'Robot unavailable'
        else:
            reason = eligibility(db, robot, user)
        if reason:
            close(db, row, reason)
    db.flush()


def sessions(db, robot):
    cleanup(db, robot.id)
    return [row for row in db.scalars(select(ManagementRecord).where(
        ManagementRecord.property_id == robot.property_id, ManagementRecord.kind == 'lidar_view_session',
        ManagementRecord.payload['status'].as_string() == 'active',
        ManagementRecord.payload['robot_id'].as_string() == robot.id)
        .order_by(ManagementRecord.created_at, ManagementRecord.id))
        if row.payload.get('robot_id') == robot.id and row.payload.get('status') == 'active']


def owned(db, request, session_id, user, robot_id=None):
    row = db.scalar(select(ManagementRecord).where(ManagementRecord.kind == 'lidar_view_session',
                                                 ManagementRecord.subject_id == session_id))
    auth = auth_session(db, request, user)
    if (not row or row.payload.get('user_id') != user.id or row.payload.get('auth_session_id') != auth.id
            or (robot_id and row.payload.get('robot_id') != robot_id)):
        raise HTTPException(404, 'LiDAR viewing session not found')
    cleanup(db, row.payload['robot_id'])
    return row


def require_viewing(db, request, robot, user, session_id):
    if not session_id:
        raise HTTPException(409, 'Select View live LiDAR to create a short-lived viewing session')
    row = owned(db, request, session_id, user, robot.id)
    if row.payload.get('status') != 'active':
        raise HTTPException(409, row.payload.get('close_reason', 'LiDAR viewing session closed'))
    reason = eligibility(db, robot, user)
    if reason:
        raise HTTPException(403, reason)
    return row


def authority_expiry(db, robot, user, auth):
    limit = date(auth.expires_at)
    if user.role == 'manager':
        grant = item(db, robot, 'lidar_grant', grant_id(robot.id, user.id))
        limit = min(limit, date(grant.payload['expires_at']))
    memberships = [membership for membership in db.scalars(select(Membership).where(
        Membership.user_id == user.id, Membership.property_id == robot.property_id))
        if membership_access(membership, user.role)]
    if memberships and all(date(membership.expires_at) for membership in memberships):
        limit = min(limit, max(date(membership.expires_at) for membership in memberships))
    return limit


def view(db, row):
    value = row.payload
    robot = db.get(Robot, value['robot_id'])
    active = sessions(db, robot) if robot else []
    return {'schema_version': '2.1', 'id': row.subject_id, 'robot_id': value['robot_id'],
            'started_at': value['started_at'],
            'status': row.payload['status'], 'expires_at': row.payload['expires_at'],
            'expires_in_seconds': max(0, round((date(row.payload['expires_at']) - at()).total_seconds(), 3))
                if row.payload['status'] == 'active' else 0,
            'absolute_expires_at': value['absolute_expires_at'], 'renew_after_seconds': 10,
            'viewer_count': len(active), 'close_reason': row.payload.get('close_reason'),
            'physical_execution_enabled': False}


class GrantInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    enabled: StrictBool
    expires_at: AwareDatetime
    reason: str = Field(min_length=12, max_length=2000)


@router.put('/robots/{robot_id}/sensors/lidar/grants/{user_id}')
def set_grant(robot_id: str, user_id: str, data: GrantInput, user=Depends(admin), db=Depends(get_db)):
    robot = record(db, Robot, robot_id, user)
    principal = db.get(User, user_id)
    if not principal or not principal.active or principal.role != 'manager' or robot.property_id not in properties(db, principal):
        raise HTTPException(422, 'Select an active property manager with access to this property')
    expires = data.expires_at.astimezone(timezone.utc)
    if not at() < expires <= at() + timedelta(hours=24):
        raise HTTPException(422, 'LiDAR grants must expire within the next 24 hours')
    value = {'robot_id': robot.id, 'user_id': principal.id, 'enabled': data.enabled,
             'expires_at': expires.isoformat(), 'granted_by': user.id, 'updated_at': now()}
    save(db, robot, 'lidar_grant', value, grant_id(robot.id, principal.id))
    cleanup(db, robot.id)
    audit(db, robot.property_id, user.id, 'lidar.grant.updated', robot.id,
          {'user_id': principal.id, 'enabled': data.enabled, 'reason': data.reason})
    return value


def publisher_records(db, robot):
    from .integration_access_v2 import IntegrationDeviceBindingV2
    bindings = [binding for binding in db.scalars(select(IntegrationDeviceBindingV2).where(
        IntegrationDeviceBindingV2.robot_id == robot.id, IntegrationDeviceBindingV2.active.is_(True)))
        if 'lidar_scan' in binding.capabilities and date(binding.expires_at) and date(binding.expires_at) > at()]
    values = []
    for binding in bindings:
        entry = item(db, robot, 'lidar_publisher_v21', binding.device_id)
        opted_in = bool(entry and entry.payload.get('binding_id') == binding.id
                        and entry.payload.get('binding_revision') == binding.revision)
        values.append({'device_id': binding.device_id, 'demand_support': 'opted_in' if opted_in else 'legacy_unverified',
                       'last_demand_poll_at': entry.payload.get('last_demand_poll_at') if opted_in else None})
    return values


@router.get('/robots/{robot_id}/sensors/lidar/health')
def health(robot_id: str, response: Response, user=Depends(viewer), db=Depends(get_db)):
    from .device_telemetry import robot_device_health
    robot = record(db, Robot, robot_id, user)
    devices = robot_device_health(db, robot.id)
    physical = [value for value in devices if value.get('data_source') == 'physical']
    report = next((value for value in physical if value['connection'] == 'online'), None)
    report = report or (physical[0] if physical else None)
    current = bool(report and report['connection'] == 'online')
    connected = report.get('lidar_connected') if current else None
    publishers = publisher_records(db, robot)
    permission = eligibility(db, robot, user)
    active = sessions(db, robot)
    response.headers['Cache-Control'] = 'no-store'
    return {'schema_version': '2.1', 'robot_id': robot.id, 'property_id': robot.property_id,
            'evaluated_at': now(), 'sensor_connected': connected,
            'health_freshness': 'fresh' if current else 'stale' if report else 'unavailable',
            'health_freshness_threshold_seconds': 60, 'last_heartbeat_at': report.get('heartbeat_at') if report else None,
            'last_received_at': report.get('received_at') if report else None,
            'viewing_allowed': permission is None, 'permission_reason': permission,
            'active_viewer_count': len(active), 'devices': devices,
            'reported_lidar_scan_hz': report.get('lidar_scan_hz') if current and report.get('connection_freshness', {}).get('lidar_scan') == 'fresh' else None,
            'publisher_demand_support': 'opted_in' if publishers and all(value['demand_support'] == 'opted_in' for value in publishers) else 'legacy_unverified',
            'publishers': publishers, 'raw_transmission_off_verified': False, 'physical_execution_enabled': False}


@router.post('/robots/{robot_id}/sensors/lidar/viewing-sessions', status_code=201)
def start(robot_id: str, request: Request, user=Depends(viewer), db=Depends(get_db)):
    robot = record(db, Robot, robot_id, user)
    reason = eligibility(db, robot, user)
    if reason:
        raise HTTPException(403, reason)
    auth = auth_session(db, request, user)
    active = sessions(db, robot)
    if len(active) >= MAX_VIEWERS or sum(row.payload['user_id'] == user.id for row in active) >= 3:
        raise HTTPException(409, 'Maximum simultaneous LiDAR viewing sessions reached')
    stamp = at()
    absolute = min(stamp + timedelta(seconds=ABSOLUTE_TTL), authority_expiry(db, robot, user, auth))
    expires = min(stamp + timedelta(seconds=VIEWER_TTL), absolute)
    session_id = uid('LIDAR-')
    value = {'robot_id': robot.id, 'user_id': user.id, 'auth_session_id': auth.id,
             'status': 'active', 'started_at': stamp.isoformat(), 'heartbeat_at': stamp.isoformat(),
             'expires_at': expires.isoformat(), 'absolute_expires_at': absolute.isoformat(),
             'demand_id': active[0].payload['demand_id'] if active else uid('LIDAR-DEMAND-')}
    row = save(db, robot, 'lidar_view_session', value, session_id)
    audit(db, robot.property_id, user.id, 'lidar.view.started', robot.id, {'session_id': session_id})
    return view(db, row)


@router.post('/lidar/viewing-sessions/{session_id}/renew')
def renew(session_id: str, request: Request, user=Depends(viewer), db=Depends(get_db)):
    row = owned(db, request, session_id, user)
    robot = db.get(Robot, row.payload['robot_id'])
    require_viewing(db, request, robot, user, session_id)
    auth = auth_session(db, request, user)
    limit = min(date(row.payload['absolute_expires_at']), authority_expiry(db, robot, user, auth))
    patch(db, row, {'heartbeat_at': now(), 'expires_at': min(at() + timedelta(seconds=VIEWER_TTL), limit).isoformat()})
    return view(db, row)


@router.delete('/lidar/viewing-sessions/{session_id}')
def stop(session_id: str, request: Request, user=Depends(viewer), db=Depends(get_db)):
    row = owned(db, request, session_id, user)
    close(db, row, 'Viewer stopped')
    return view(db, row)


@router.get('/lidar/viewing-sessions/{session_id}/scan')
def scan(session_id: str, request: Request, response: Response, user=Depends(viewer), db=Depends(get_db)):
    from .integration_sensors_v2 import sensor_snapshot
    row = owned(db, request, session_id, user)
    robot = db.get(Robot, row.payload['robot_id'])
    require_viewing(db, request, robot, user, session_id)
    response.headers['Cache-Control'] = 'no-store'
    return sensor_snapshot(db, robot, 'lidar', not_before=row.payload['started_at'])


class PublisherIdentity(BaseModel):
    model_config = ConfigDict(extra='forbid')
    schema_version: Literal['2.1'] = '2.1'
    property_id: str = Field(min_length=1, max_length=100)
    robot_id: str = Field(min_length=1, max_length=100)
    device_id: str = Field(min_length=1, max_length=100)


@router.post('/integrations/lidar-viewing/register')
def register(data: PublisherIdentity, user=Depends(integrator), db=Depends(get_db)):
    from .integration_access_v2 import integration_device
    binding = integration_device(db, user, data.property_id, data.robot_id, data.device_id, 'lidar_scan')
    robot = db.get(Robot, data.robot_id)
    value = {'schema_version': '2.1', 'device_id': data.device_id, 'robot_id': robot.id,
             'binding_id': binding.id, 'binding_revision': binding.revision, 'registered_at': now(),
             'publisher_user_id': user.id, 'demand_id': None, 'demand_expires_at': None}
    save(db, robot, 'lidar_publisher_v21', value, data.device_id)
    return {'schema_version': '2.1', 'registered': True, 'device_id': data.device_id,
            'publisher_demand_support': 'opted_in', 'raw_transmission_off_verified': False,
            'poll_interval_seconds': 1, 'max_transmission_seconds': PUBLISHER_TTL,
            'physical_execution_enabled': False}


@router.get('/integrations/lidar-demand')
def demand(property_id: str, robot_id: str, device_id: str, request: Request, response: Response,
           user=Depends(integrator), db=Depends(get_db)):
    from .integration_access_v2 import integration_device
    binding = integration_device(db, user, property_id, robot_id, device_id, 'lidar_scan')
    robot = db.get(Robot, robot_id)
    publisher = item(db, robot, 'lidar_publisher_v21', device_id)
    if not publisher or publisher.payload.get('binding_id') != binding.id or publisher.payload.get('binding_revision') != binding.revision:
        raise HTTPException(409, 'Register this publisher for the v2.1 on-demand LiDAR contract first')
    active = sessions(db, robot)
    stamp = at()
    publisher_auth = auth_session(db, request, user)
    # Each viewer expiry is already bounded by its authentication and grant.
    expiry = min(stamp + timedelta(seconds=PUBLISHER_TTL), date(binding.expires_at),
                 date(publisher_auth.expires_at), max(date(row.payload['expires_at']) for row in active)) if active else stamp
    demand_id = active[0].payload['demand_id'] if active else None
    publisher.payload = {**publisher.payload, 'last_demand_poll_at': stamp.isoformat(),
                         'demand_id': demand_id, 'demand_expires_at': expiry.isoformat()}
    publisher.updated_at = stamp.isoformat()
    db.flush()
    response.headers['Cache-Control'] = 'no-store'
    return {'schema_version': '2.1', 'property_id': robot.property_id, 'robot_id': robot.id,
            'device_id': device_id, 'demanded': bool(active), 'demand_id': demand_id,
            'viewer_count': len(active), 'expires_at': expiry.isoformat(),
            'max_transmission_seconds': max(0, round((expiry - stamp).total_seconds(), 3)),
            'poll_interval_seconds': 1, 'target_preview_hz': 3,
            'local_sensor_acquisition_must_continue': True, 'physical_execution_enabled': False}


def require_publishing_demand(db, user, property_id, robot_id, device_id, *, demand_id=None, version='2.0'):
    from .integration_access_v2 import integration_device
    binding = integration_device(db, user, property_id, robot_id, device_id, 'lidar_scan')
    robot = db.get(Robot, robot_id)
    active = sessions(db, robot)
    if not active:
        raise HTTPException(409, 'Raw LiDAR viewing is off; no active authorized viewer demand')
    publisher = item(db, robot, 'lidar_publisher_v21', device_id)
    opted_in = bool(publisher and publisher.payload.get('binding_id') == binding.id
                    and publisher.payload.get('binding_revision') == binding.revision)
    if opted_in or version == '2.1':
        if version != '2.1':
            raise HTTPException(409, 'This publisher opted into v2.1; use the on-demand scan endpoint and demand_id')
        value = publisher.payload if opted_in else {}
        expiry = date(value.get('demand_expires_at'))
        if (not demand_id or value.get('demand_id') != demand_id or not expiry or expiry <= at()
                or not any(row.payload.get('demand_id') == demand_id for row in active)):
            raise HTTPException(409, 'LiDAR publishing demand is absent, changed or expired; poll demand again')


async def run_lidar_cleanup():
    while True:
        await asyncio.sleep(1)
        try:
            with SessionLocal() as db:
                cleanup(db)
                db.commit()
        except Exception:
            import logging
            logging.getLogger(__name__).exception('LiDAR viewing lease cleanup failed')
