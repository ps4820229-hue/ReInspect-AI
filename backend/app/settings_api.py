"""Persisted property policies and account settings; no physical transport."""
import os
from typing import Annotated, Literal, Union
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import delete, func, select

from .db import get_db, now
from .models import Evidence, Observation, Property, Session
from .security import COOKIE, current_user, hash_password, manager, properties, scope, token_hash, verify_password
from .services import audit

router = APIRouter(prefix='/api/v1')


class StrictInput(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)


class PropertyValues(StrictInput):
    name: str = Field(min_length=2, max_length=160)
    address: str = Field(max_length=300)
    property_type: str = Field(min_length=2, max_length=80)
    time_zone: str = Field(min_length=3, max_length=80)
    working_hours_start: str = Field(pattern=r'^([01][0-9]|2[0-3]):[0-5][0-9]$')
    working_hours_end: str = Field(pattern=r'^([01][0-9]|2[0-3]):[0-5][0-9]$')

    @field_validator('name', 'property_type')
    @classmethod
    def nonblank(cls, value):
        if len(value.strip()) < 2:
            raise ValueError('Enter at least two non-space characters')
        return value.strip()

    @field_validator('time_zone')
    @classmethod
    def valid_timezone(cls, value):
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError('Use a valid IANA time zone, such as Asia/Kolkata')
        return value


class InspectionValues(StrictInput):
    default_priority: Literal['low', 'normal', 'high', 'urgent']


class StorageValues(StrictInput):
    evidence_retention_days: int = Field(ge=1, le=3650, strict=True)
    maintenance_retention_days: int = Field(ge=30, le=3650, strict=True)


class PropertySection(StrictInput):
    section: Literal['property']
    values: PropertyValues


class InspectionSection(StrictInput):
    section: Literal['inspection']
    values: InspectionValues


class StorageSection(StrictInput):
    section: Literal['storage']
    values: StorageValues


SettingsUpdate = Annotated[Union[PropertySection, InspectionSection, StorageSection], Field(discriminator='section')]


def property_settings(p):
    values = p.settings or {}
    return {
        'property_id': p.id,
        'property': {'name': p.name, 'address': values.get('address', ''),
                     'property_type': values.get('property_type', 'Residential'),
                     'time_zone': values.get('time_zone', values.get('timezone', 'Asia/Kolkata')),
                     'working_hours_start': values.get('working_hours_start', '09:00'),
                     'working_hours_end': values.get('working_hours_end', '18:00')},
        'inspection': {'default_priority': values.get('default_priority', 'normal'),
                       'verification_required': True, 'human_review_insufficient': True},
        'storage': {'evidence_retention_days': values.get('evidence_retention_days', 365),
                    'maintenance_retention_days': values.get('maintenance_retention_days', 1825),
                    'automatic_deletion_enabled': False},
    }


@router.get('/properties/{id}/settings')
def read_settings(id: str, user=Depends(manager), db=Depends(get_db)):
    scope(db, user, id)
    return property_settings(db.get(Property, id))


@router.put('/properties/{id}/settings')
def save_settings(id: str, data: SettingsUpdate, user=Depends(manager), db=Depends(get_db)):
    scope(db, user, id)
    p = db.get(Property, id)
    values = data.values.model_dump()
    if data.section == 'property':
        p.name = values.pop('name')
        values['timezone'] = values['time_zone']
        values['configured'] = True
    p.settings = {**(p.settings or {}), **values}
    audit(db, id, user.id, 'settings.' + data.section, id, values)
    return property_settings(p)


def request_token(request):
    auth = request.headers.get('authorization', '')
    return auth[7:] if auth.startswith('Bearer ') else request.cookies.get(COOKIE, '')


@router.get('/auth/sessions')
def sessions(request: Request, user=Depends(current_user), db=Depends(get_db)):
    current_hash = token_hash(request_token(request))
    return [{'id': s.id, 'created_at': s.created_at, 'expires_at': s.expires_at,
             'current': s.token_hash == current_hash}
            for s in db.scalars(select(Session).where(Session.user_id == user.id, Session.expires_at > now()).order_by(Session.created_at.desc()))]


@router.post('/auth/sessions/revoke-others')
def revoke_sessions(request: Request, user=Depends(current_user), db=Depends(get_db)):
    result = db.execute(delete(Session).where(Session.user_id == user.id, Session.token_hash != token_hash(request_token(request))))
    for property_id in properties(db, user):
        audit(db, property_id, user.id, 'session.revoke_others', user.id, {'revoked': result.rowcount})
    return {'revoked': result.rowcount}


class PasswordUpdate(StrictInput):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=12, max_length=200)
    confirm_password: str = Field(min_length=12, max_length=200)

    @model_validator(mode='after')
    def passwords_match(self):
        if self.new_password != self.confirm_password:
            raise ValueError('New password and confirmation do not match')
        if self.new_password == self.current_password:
            raise ValueError('Choose a different password')
        return self


@router.put('/auth/password')
def change_password(data: PasswordUpdate, request: Request, user=Depends(current_user), db=Depends(get_db)):
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(403, 'Current password is incorrect')
    user.password_hash = hash_password(data.new_password)
    revoked = revoke_sessions(request, user, db)['revoked']
    for property_id in properties(db, user):
        audit(db, property_id, user.id, 'account.password_changed', user.id)
    return {'ok': True, 'revoked': revoked}


@router.get('/manager/system-status')
def system_status(user=Depends(manager), db=Depends(get_db)):
    ids = properties(db, user)
    count, latest = db.execute(select(func.count(), func.max(Observation.created_at)).where(Observation.property_id.in_(ids))).one()
    evidence_count, evidence_bytes = db.execute(select(func.count(), func.coalesce(func.sum(Evidence.size), 0)).where(Evidence.property_id.in_(ids))).one()
    return {'health': {'status': 'ok', 'mode': os.environ.get('ROBOT_MODE', 'simulation'), 'physical_dispatch_enabled': False,
                       'allow_live_connection': False},
            'ai': {'last_event_at': latest, 'event_count': count,
                   'availability': 'no_events_received' if latest is None else 'events_received',
                   'live_service_connected': False},
            'storage': {'evidence_bytes': evidence_bytes, 'evidence_count': evidence_count,
                        'automatic_deletion_enabled': False},
            'backup': {'available': False, 'last_backup_at': None,
                       'message': 'No application-managed backup has been created. Follow the documented offline backup procedure.'},
            'checked_at': now()}
