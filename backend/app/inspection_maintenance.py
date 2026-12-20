"""Explicit manager decisions bridge private AI receipts to normal maintenance.

No inference, position, privacy approval or robot command is generated here.
The existing passive ingestion/review schemas and private files stay unchanged.
"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator
from sqlalchemy import select, update
from sqlalchemy.exc import OperationalError
from .db import get_db, now
from .models import Checkpoint, ManagementRecord, Robot, Ticket
from .integration_models_v2 import PassiveObservationV2, PassiveEvidenceV2
from .security import manager, record, current_user
from .services import CATEGORIES, audit, get_or_create_ticket, transition
from .worker_services import notify_managers
from .resident_api import InboxAction

router = APIRouter(prefix='/api/v2/manager', tags=['Manager-confirmed inspection maintenance'])
KIND = 'passive_maintenance'


def association(db, observation):
    return db.scalar(select(ManagementRecord).where(ManagementRecord.property_id == observation.property_id,
        ManagementRecord.kind == KIND, ManagementRecord.subject_id == observation.id))


def link_view(db, entry):
    if not entry:
        return {'schema_version': '2.1', 'linked': False, 'automatic_confirmation': False}
    ticket = db.get(Ticket, entry.payload['ticket_id'])
    return {'schema_version': '2.1', 'linked': True, **entry.payload,
            'ticket_status': ticket.status if ticket else 'unavailable', 'automatic_confirmation': False}


@router.get('/passive-observations/{observation_id}')
def source_observation(observation_id: str, user=Depends(manager), db=Depends(get_db)):
    from .passive_ai_v2 import observation_view
    return observation_view(db, record(db, PassiveObservationV2, observation_id, user))


@router.get('/passive-observations/{observation_id}/maintenance')
def maintenance_link(observation_id: str, user=Depends(manager), db=Depends(get_db)):
    observation = record(db, PassiveObservationV2, observation_id, user)
    return link_view(db, association(db, observation))


class Confirmation(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    schema_version: Literal['2.1'] = '2.1'
    checkpoint_id: str = Field(min_length=1, max_length=100)
    category: str = Field(min_length=1, max_length=80)
    reason: str = Field(min_length=10, max_length=2000)
    evidence_reviewed: StrictBool
    location_confirmed: StrictBool

    @model_validator(mode='after')
    def explicit_decision(self):
        if not self.evidence_reviewed or not self.location_confirmed:
            raise ValueError('Explicit evidence review and location confirmation are required')
        if self.category not in CATEGORIES:
            raise ValueError('Select a supported maintenance category')
        return self


@router.post('/passive-observations/{observation_id}/maintenance')
def confirm_maintenance(observation_id: str, data: Confirmation, user=Depends(manager), db=Depends(get_db)):
    observation = record(db, PassiveObservationV2, observation_id, user)
    checkpoint = record(db, Checkpoint, data.checkpoint_id, user)
    robot = db.get(Robot, observation.robot_id)
    if (checkpoint.property_id != observation.property_id or not checkpoint.active
            or checkpoint.access_scope != 'shared' or not robot or checkpoint.floor_id != robot.floor_id):
        raise HTTPException(422, 'Choose an existing active shared location on the registered robot floor')
    # Serialize confirmations at the same real location, including different
    # repeated observations. No coordinate/name value is changed by this lock.
    try:
        db.execute(update(Checkpoint).where(Checkpoint.id == checkpoint.id).values(name=Checkpoint.name))
    except OperationalError:
        raise HTTPException(409, 'This review changed concurrently. Refresh and retry the explicit decision') from None
    previous = association(db, observation)
    if previous:
        if previous.payload['checkpoint_id'] != checkpoint.id or previous.payload['category'] != data.category:
            raise HTTPException(409, 'This observation already has a maintenance decision at another location or category')
        return {**link_view(db, previous), 'created_ticket': False, 'already_linked': True}
    if observation.review == 'dismissed':
        raise HTTPException(409, 'This observation was dismissed. Reopen its review before confirming maintenance')
    evidence = db.scalar(select(PassiveEvidenceV2).where(PassiveEvidenceV2.observation_id == observation.id))
    if not evidence:
        raise HTTPException(409, 'Private inspection evidence has not arrived. Keep the observation under review')
    ticket, created = get_or_create_ticket(db, observation.property_id, checkpoint.id, data.category, 'ai_manager_review', user.id)
    if created:
        transition(db, ticket, 'UNDER_REVIEW', user.id, 'Manager reviewed private AI evidence and confirmed maintenance at an existing location: ' + data.reason)
    stamp = now()
    value = {'observation_id': observation.id, 'ticket_id': ticket.id, 'checkpoint_id': checkpoint.id,
        'category': data.category, 'decision': 'manager_confirmed', 'confirmed_by': user.id,
        'confirmed_at': stamp, 'reason': data.reason, 'location_source': 'manager_selected_existing_checkpoint',
        'map_alignment_verified': False, 'evidence_shared_with_worker': False}
    entry = ManagementRecord(property_id=observation.property_id, kind=KIND, subject_id=observation.id, payload=value)
    db.add(entry)
    observation.review = 'reviewed'; observation.review_reason = data.reason
    observation.reviewed_by = user.id; observation.reviewed_at = stamp
    audit(db, observation.property_id, user.id, 'passive_ai.maintenance_confirmed', observation.id,
          {'ticket_id': ticket.id, 'checkpoint_id': checkpoint.id, 'created_ticket': created,
           'manager_attested_evidence_review': True, 'manager_attested_location': True})
    notify_managers(db, ticket.property_id, 'Inspection linked to maintenance',
        'A manager confirmed maintenance after reviewing inspection evidence. Review the work order before assignment.',
        ticket.id, 'passive-maintenance:' + observation.id)
    db.flush()
    return {**link_view(db, entry), 'created_ticket': created, 'already_linked': False}


@router.get('/work-orders/{ticket_id}/inspection-origins')
def inspection_origins(ticket_id: str, user=Depends(manager), db=Depends(get_db)):
    ticket = record(db, Ticket, ticket_id, user)
    entries = db.scalars(select(ManagementRecord).where(ManagementRecord.property_id == ticket.property_id,
        ManagementRecord.kind == KIND, ManagementRecord.payload['ticket_id'].as_string() == ticket.id)
        .order_by(ManagementRecord.created_at))
    return {'schema_version': '2.1', 'ticket_id': ticket.id,
            'origins': [entry.payload for entry in entries], 'private_evidence_requires_manager': True}


inbox_router = APIRouter(prefix='/api/v2', tags=['Property-scoped notifications'])


@inbox_router.post('/notifications/actions')
def scoped_notifications(data: InboxAction,
                         property_id: str = Query(min_length=1, max_length=100),
                         user=Depends(current_user), db=Depends(get_db)):
    from .resident_api import scoped_inbox_action
    if user.role not in ['admin', 'manager']:
        raise HTTPException(403, 'Administrator or manager permission required')
    return scoped_inbox_action(data, user, db, property_id)
