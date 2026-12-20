"""Authorized passive physical AI receipts, never robot or ticket commands.

The v1 active/recorded observation and evidence boundaries remain unchanged.
All timing/privacy/model claims below are attributed publisher reports, not a
claim that this server has physically commissioned a camera or inspected a site.
"""
import hashlib
import io
import json
import warnings
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, Request
from fastapi.routing import APIRoute
from fastapi.responses import Response
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from .db import get_db, now, uid, RUNTIME
from .models import Robot, User, Floor, Checkpoint
from .security import manager, integrator, properties, record, scope
from .services import audit
from .camera_api import privacy_scope
from .integration_models_v2 import PassiveInspectionSessionV2, PassiveObservationV2, PassiveEvidenceV2

MAX_UPLOAD = 2 * 1024 * 1024
MAX_METADATA = 256 * 1024
MAX_AGE_SECONDS = 300
MAX_IMAGE_PIXELS = 1920 * 1080
Identifier = Annotated[str, Field(min_length=1, max_length=100, pattern=r'^[A-Za-z0-9][A-Za-z0-9_.:@-]*$')]
Digest = Annotated[str, Field(pattern=r'^[a-f0-9]{64}$')]


class BoundedPassiveRoute(APIRoute):
    """Bound bodies before JSON/multipart parsing or temporary-file spooling."""
    def get_route_handler(self):
        original = super().get_route_handler()
        async def bounded(request: Request):
            if request.method == 'POST':
                limit = 3 * 1024 * 1024 if request.url.path.endswith('/integrations/passive-evidence') else MAX_METADATA
                try:
                    advertised = int(request.headers.get('content-length', '0'))
                except ValueError:
                    raise HTTPException(400, 'Invalid Content-Length') from None
                if advertised < 0:
                    raise HTTPException(400, 'Invalid Content-Length')
                if advertised > limit:
                    raise HTTPException(413, 'Passive inspection request exceeds its bounded body size')
                body = bytearray()
                async for chunk in request.stream():
                    if len(body) + len(chunk) > limit:
                        raise HTTPException(413, 'Passive inspection request exceeds its bounded body size')
                    body.extend(chunk)
                request._body = bytes(body)
            return await original(request)
        return bounded


router = APIRouter(prefix='/api/v2', tags=['Passive physical AI v2'], route_class=BoundedPassiveRoute)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True, allow_inf_nan=False)


def instant(value):
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00')) if isinstance(value, str) else value
        if not parsed.tzinfo or parsed.utcoffset() is None:
            raise ValueError('UTC offset required')
        return parsed.astimezone(timezone.utc)
    except (ValueError, TypeError, AttributeError):
        raise ValueError('Timezone-aware timestamp required') from None


class PassiveSessionAuthorizationV2(StrictModel):
    binding_id: Identifier
    expires_in_seconds: Annotated[int, Field(strict=True, ge=60, le=28800)] = 3600
    reason: Annotated[str, Field(min_length=10, max_length=2000)]
    unlocalized_capture_allowed: Annotated[bool, Field(strict=True)] = False
    privacy_review_confirmed: Literal[True]

    @field_validator('privacy_review_confirmed', mode='before')
    @classmethod
    def explicit_privacy_review(cls, value):
        if value is not True:
            raise ValueError('Explicit privacy review confirmation is required')
        return value


class PassiveModelIdentityV2(StrictModel):
    model_id: Identifier
    version: Annotated[str, Field(min_length=1, max_length=100)]
    sha256: Digest


class PassiveDetectionV2(StrictModel):
    label: Annotated[str, Field(min_length=1, max_length=100)]
    confidence: Annotated[float, Field(strict=True, ge=0, le=1)] | None = None
    # Pixel geometry belongs to the captured evidence, never the building map.
    bbox_xywh_normalized: Annotated[list[Annotated[float, Field(strict=True, ge=0, le=1)]], Field(min_length=4, max_length=4)] | None = None

    @model_validator(mode='after')
    def box_bounds(self):
        if self.bbox_xywh_normalized:
            x, y, w, h = self.bbox_xywh_normalized
            if w <= 0 or h <= 0 or x + w > 1.000001 or y + h > 1.000001:
                raise ValueError('Bounding box must fit captured image')
        return self


class PassiveObservationEventV2(StrictModel):
    schema_version: Literal['2.0'] = '2.0'
    data_source: Literal['physical']
    event_id: Identifier
    property_id: Identifier
    robot_id: Identifier
    device_id: Identifier
    inspection_session_id: Identifier
    frame_id: Identifier
    captured_at: str
    timestamp_basis: Literal['synchronized_utc', 'device_utc_unverified']
    clock_uncertainty_ms: Annotated[float, Field(strict=True, ge=0, le=60000)] | None = None
    model: PassiveModelIdentityV2
    category: Annotated[str, Field(min_length=1, max_length=100)]
    confidence: Annotated[float, Field(strict=True, ge=0, le=1)] | None = None
    detections: Annotated[list[PassiveDetectionV2], Field(max_length=64)] = Field(default_factory=list)
    frame_sha256: Digest | None = None
    map_id: Identifier | None = None
    map_revision: Identifier | None = None
    checkpoint_id: Identifier | None = None
    camera_orientation: Literal['UNKNOWN', 'FORWARD', 'REAR', 'LEFT', 'RIGHT', 'UP', 'DOWN'] = 'UNKNOWN'
    # A submitted map reference is not a verified physical transform. This
    # software has no commissioned TF registry; a publisher cannot promote it.
    localization_verified: Literal[False] = False
    privacy_enforced: Literal[True]
    privacy_configuration_digest: Digest

    @field_validator('privacy_enforced', mode='before')
    @classmethod
    def explicit_privacy_attestation(cls, value):
        if value is not True:
            raise ValueError('Explicit publisher privacy attestation is required')
        return value

    @field_validator('localization_verified', mode='before')
    @classmethod
    def no_publisher_self_verification(cls, value):
        if value is not False:
            raise ValueError('Physical map alignment has not been independently verified')
        return value

    @field_validator('captured_at')
    @classmethod
    def canonical_timestamp(cls, value):
        return instant(value).isoformat()

    @model_validator(mode='after')
    def spatial_reference(self):
        if self.timestamp_basis == 'synchronized_utc' and self.clock_uncertainty_ms is None:
            raise ValueError('Synchronized timestamps require measured clock uncertainty')
        if bool(self.map_id) != bool(self.map_revision):
            raise ValueError('Map ID and revision must be supplied together')
        if self.checkpoint_id and not self.map_id:
            raise ValueError('Checkpoint requires an exact map reference')
        if self.localization_verified and not self.map_id:
            raise ValueError('Verified localization requires an exact map reference')
        return self


class PassiveBinaryMaskV2(StrictModel):
    encoding: Literal['binary-rle-row-major-start-zero']
    width: Annotated[int, Field(strict=True, ge=1, le=1920)]
    height: Annotated[int, Field(strict=True, ge=1, le=1080)]
    counts: Annotated[list[Annotated[int, Field(strict=True, ge=0, le=MAX_IMAGE_PIXELS)]], Field(min_length=1, max_length=32768)]

    @model_validator(mode='after')
    def bounded_geometry(self):
        if self.width * self.height > MAX_IMAGE_PIXELS or sum(self.counts) != self.width * self.height:
            raise ValueError('RLE counts must cover exactly the bounded image')
        if any(value == 0 for value in self.counts[1:]):
            raise ValueError('Only the initial zero-background run may be empty')
        return self


class PassiveEvidenceAssociationV2(StrictModel):
    property_id: Identifier
    robot_id: Identifier
    device_id: Identifier
    inspection_session_id: Identifier
    event_id: Identifier
    frame_id: Identifier
    captured_at: str
    model: PassiveModelIdentityV2
    frame_sha256: Digest
    mask: PassiveBinaryMaskV2 | None = None

    @field_validator('captured_at')
    @classmethod
    def canonical_timestamp(cls, value):
        return instant(value).isoformat()


class PassiveReviewV2(StrictModel):
    decision: Literal['reviewed', 'dismissed', 'needs_review']
    reason: Annotated[str, Field(min_length=10, max_length=2000)]


class PassiveSessionReceiptV2(StrictModel):
    id: str
    property_id: str
    binding_id: str
    binding_revision: int
    robot_id: str
    device_id: str
    authorized_by: str
    created_at: str
    expires_at: str
    reason: str
    unlocalized_capture_allowed: bool
    privacy_digest: Digest
    revoked_at: str | None


class PassiveAuthorizationReceiptV2(PassiveSessionReceiptV2):
    physical_execution_enabled: Literal[False]
    review_required: Literal[True]


class PassiveObservationReceiptV2(StrictModel):
    id: str
    property_id: str
    event_id: str
    robot_id: str
    frame_id: str
    inspection_session_id: str
    received_at: str
    captured_at: str
    payload: PassiveObservationEventV2
    payload_hash: Digest
    review: Literal['pending', 'reviewed', 'dismissed', 'needs_review']
    review_reason: str | None
    reviewed_by: str | None
    reviewed_at: str | None
    evidence_id: str | None
    freshness: Literal['fresh', 'stale', 'unverified']
    timestamp_verification: Literal['publisher_reported']
    automatic_defect_confirmation: Literal[False]
    physical_execution_enabled: Literal[False]
    map_alignment_verified: Literal[False]


class PassiveObservationIngestReceiptV2(StrictModel):
    created: bool
    observation: PassiveObservationReceiptV2


class PassiveObservationPageV2(StrictModel):
    observations: list[PassiveObservationReceiptV2]
    next_before: str | None
    server_time: str


class PassiveEvidenceReceiptV2(StrictModel):
    id: str
    observation_id: str
    original_sha256: Digest
    sha256: Digest
    media_type: Literal['image/jpeg', 'image/png']
    size: int
    width: int
    height: int
    created_at: str
    retrieval_path: str
    private: Literal[True]


class PassiveEvidenceIngestReceiptV2(StrictModel):
    created: bool
    evidence: PassiveEvidenceReceiptV2


def binding_for_manager(db, user, binding_id):
    from .integration_access_v2 import IntegrationDeviceBindingV2, integration_device
    binding = db.get(IntegrationDeviceBindingV2, binding_id)
    if not binding:
        raise HTTPException(404, 'Device binding not found')
    scope(db, user, binding.property_id)
    integration = db.get(User, binding.integration_user_id)
    if not integration or not integration.active:
        raise HTTPException(409, 'Device publisher is unavailable')
    checked = integration_device(db, integration, binding.property_id, binding.robot_id, binding.device_id, 'passive_ai')
    if checked.id != binding.id:
        raise HTTPException(409, 'Device binding changed')
    return binding


def session_view(row):
    return {key: getattr(row, key) for key in ('id', 'property_id', 'binding_id', 'binding_revision', 'robot_id', 'device_id', 'authorized_by', 'created_at', 'expires_at', 'reason', 'unlocalized_capture_allowed', 'privacy_digest', 'revoked_at')}


def active_session(db, user, payload, capability='passive_ai'):
    from .integration_access_v2 import integration_device
    binding = integration_device(db, user, payload.property_id, payload.robot_id, payload.device_id, capability)
    if capability == 'passive_evidence':
        integration_device(db, user, payload.property_id, payload.robot_id, payload.device_id, 'passive_ai')
    row = db.get(PassiveInspectionSessionV2, payload.inspection_session_id)
    if not row or row.property_id != payload.property_id or row.binding_id != binding.id or row.binding_revision != binding.revision or row.robot_id != payload.robot_id or row.device_id != payload.device_id:
        raise HTTPException(403, 'An explicit matching passive inspection authorization is required')
    author = db.get(User, row.authorized_by)
    if row.revoked_at or instant(row.expires_at) <= datetime.now(timezone.utc) or not author or not author.active or author.role != 'manager' or row.property_id not in properties(db, author):
        raise HTTPException(403, 'Passive inspection authorization expired or revoked')
    robot = db.get(Robot, row.robot_id)
    current_privacy = privacy_scope(db, robot)
    if current_privacy['configuration_digest'] != row.privacy_digest:
        raise HTTPException(403, 'Privacy configuration changed; a new inspection authorization is required')
    return row, binding, robot, current_privacy


@router.post('/manager/passive-inspection-sessions', status_code=201, response_model=PassiveAuthorizationReceiptV2)
def authorize_session(payload: PassiveSessionAuthorizationV2, db=Depends(get_db), user=Depends(manager)):
    binding = binding_for_manager(db, user, payload.binding_id)
    robot = db.get(Robot, binding.robot_id)
    privacy = privacy_scope(db, robot)
    if payload.unlocalized_capture_allowed and privacy['restricted_zones']:
        raise HTTPException(409, 'Unlocalized capture cannot enforce configured world privacy zones')
    row = PassiveInspectionSessionV2(id=uid('PAUTH-'), property_id=binding.property_id, binding_id=binding.id, binding_revision=binding.revision, robot_id=binding.robot_id, device_id=binding.device_id,
        authorized_by=user.id, expires_at=min(datetime.now(timezone.utc) + timedelta(seconds=payload.expires_in_seconds), instant(binding.expires_at)).isoformat(), reason=payload.reason,
        unlocalized_capture_allowed=payload.unlocalized_capture_allowed, privacy_digest=privacy['configuration_digest'])
    db.add(row); db.flush()
    audit(db, row.property_id, user.id, 'passive_ai.session.authorized', row.id, {'binding_id': binding.id, 'expires_at': row.expires_at, 'unlocalized_capture_allowed': row.unlocalized_capture_allowed})
    return {**session_view(row), 'physical_execution_enabled': False, 'review_required': True}


@router.get('/manager/passive-inspection-sessions')
def list_sessions(property_id: str, db=Depends(get_db), user=Depends(manager)):
    scope(db, user, property_id)
    rows = db.scalars(select(PassiveInspectionSessionV2).where(PassiveInspectionSessionV2.property_id == property_id).order_by(PassiveInspectionSessionV2.created_at.desc()).limit(100))
    return {'sessions': [session_view(row) for row in rows], 'server_time': now()}


@router.get('/manager/passive-devices')
def list_passive_devices(property_id: str, db=Depends(get_db), user=Depends(manager)):
    from .integration_access_v2 import IntegrationDeviceBindingV2
    scope(db, user, property_id)
    result = []
    for binding in db.scalars(select(IntegrationDeviceBindingV2).where(IntegrationDeviceBindingV2.property_id == property_id, IntegrationDeviceBindingV2.active.is_(True))):
        try:
            binding_for_manager(db, user, binding.id)
        except HTTPException:
            continue
        robot = db.get(Robot, binding.robot_id)
        result.append({'id': binding.id, 'robot_id': binding.robot_id, 'robot_name': robot.name, 'device_id': binding.device_id,
            'expires_at': binding.expires_at, 'evidence_authorized': 'passive_evidence' in binding.capabilities,
            'unlocalized_capture_available': not bool(privacy_scope(db, robot)['restricted_zones'])})
    return {'devices': result}


@router.delete('/manager/passive-inspection-sessions/{session_id}', response_model=PassiveSessionReceiptV2)
def revoke_session(session_id: str, db=Depends(get_db), user=Depends(manager)):
    row = record(db, PassiveInspectionSessionV2, session_id, user)
    if not row.revoked_at:
        row.revoked_at = now()
        audit(db, row.property_id, user.id, 'passive_ai.session.revoked', row.id)
    return session_view(row)


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def observation_view(db, row):
    evidence = db.scalar(select(PassiveEvidenceV2).where(PassiveEvidenceV2.observation_id == row.id))
    age = (datetime.now(timezone.utc) - instant(row.captured_at)).total_seconds()
    bounded_clock = row.payload.get('timestamp_basis') == 'synchronized_utc' and row.payload.get('clock_uncertainty_ms') is not None and row.payload['clock_uncertainty_ms'] <= 100
    return {'id': row.id, 'property_id': row.property_id, 'event_id': row.event_id, 'robot_id': row.robot_id, 'frame_id': row.frame_id,
        'inspection_session_id': row.inspection_session_id, 'received_at': row.received_at, 'captured_at': row.captured_at, 'payload': row.payload,
        'payload_hash': row.payload_hash, 'review': row.review, 'review_reason': row.review_reason, 'reviewed_by': row.reviewed_by, 'reviewed_at': row.reviewed_at,
        'evidence_id': evidence.id if evidence else None, 'freshness': ('fresh' if -2 <= age <= 15 else 'stale') if bounded_clock else 'unverified', 'timestamp_verification': 'publisher_reported',
        'automatic_defect_confirmation': False, 'physical_execution_enabled': False, 'map_alignment_verified': False}


@router.post('/integrations/passive-observations', status_code=201, response_model=PassiveObservationIngestReceiptV2)
def ingest_observation(payload: PassiveObservationEventV2, db=Depends(get_db), user=Depends(integrator)):
    session, binding, robot, privacy = active_session(db, user, payload)
    value = payload.model_dump(mode='json')
    digest = canonical_hash(value)
    existing = db.scalar(select(PassiveObservationV2).where(PassiveObservationV2.binding_id == binding.id, PassiveObservationV2.event_id == payload.event_id))
    if existing:
        if existing.payload_hash != digest:
            raise HTTPException(409, 'Event identity is immutable')
        return {'created': False, 'observation': observation_view(db, existing)}
    if len(json.dumps(value)) > MAX_METADATA:
        raise HTTPException(413, 'Observation metadata is too large')
    captured = instant(payload.captured_at)
    age = (datetime.now(timezone.utc) - captured).total_seconds()
    if not -2 <= age <= MAX_AGE_SECONDS or captured < instant(session.created_at) - timedelta(seconds=2) or captured > instant(session.expires_at):
        raise HTTPException(422, 'Capture timestamp is outside the authorized fresh inspection interval')
    if payload.privacy_configuration_digest != session.privacy_digest:
        raise HTTPException(403, 'Capture privacy configuration does not match authorization')
    floor = db.get(Floor, robot.floor_id)
    if payload.map_id and (not floor or payload.map_id != floor.map_id or payload.map_revision != floor.map_revision):
        raise HTTPException(422, 'Map reference does not match the registered robot floor')
    if payload.checkpoint_id:
        point = db.get(Checkpoint, payload.checkpoint_id)
        if not point or point.property_id != payload.property_id or point.floor_id != robot.floor_id:
            raise HTTPException(422, 'Checkpoint reference does not match the registered robot floor')
    if not session.unlocalized_capture_allowed or privacy['restricted_zones']:
        raise HTTPException(403, 'Unlocalized capture is not authorized for this privacy scope')
    model_key = canonical_hash(value['model'])
    for same_frame in db.scalars(select(PassiveObservationV2).where(PassiveObservationV2.binding_id == binding.id, PassiveObservationV2.frame_id == payload.frame_id)):
        if same_frame.captured_at != payload.captured_at or same_frame.payload.get('frame_sha256') != payload.frame_sha256:
            raise HTTPException(409, 'Frame identity is immutable')
        if same_frame.model_key == model_key:
            raise HTTPException(409, 'This exact frame and model already has an event')
    threshold = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
    if db.scalar(select(func.count()).select_from(PassiveObservationV2).where(PassiveObservationV2.binding_id == binding.id, PassiveObservationV2.received_at > threshold)) >= 10:
        raise HTTPException(429, 'Passive event rate exceeds 10 events per second per device')
    row = PassiveObservationV2(id=uid('PAI-'), property_id=payload.property_id, binding_id=binding.id, inspection_session_id=session.id,
        event_id=payload.event_id, robot_id=payload.robot_id, frame_id=payload.frame_id, model_key=model_key, captured_at=payload.captured_at,
        received_at=now(), payload=value, payload_hash=digest, review='pending')
    try:
        with db.begin_nested():
            db.add(row); db.flush()
    except IntegrityError:
        raise HTTPException(409, 'Event or frame identity was concurrently registered; retry the identical event') from None
    audit(db, row.property_id, user.id, 'passive_ai.observation.received', row.id, {'event_id': row.event_id, 'frame_id': row.frame_id, 'review_required': True})
    from .worker_services import notify_managers
    notify_managers(db, row.property_id, 'AI observation awaiting review',
        'A device observation requires manager evidence review. No defect or location has been confirmed.',
        None, 'passive-observation:' + row.id)
    return {'created': True, 'observation': observation_view(db, row)}


def evidence_receipt(row):
    return {'id': row.id, 'observation_id': row.observation_id, 'original_sha256': row.original_sha256, 'sha256': row.sha256,
        'media_type': row.media_type, 'size': row.size, 'width': row.width, 'height': row.height, 'created_at': row.created_at,
        'retrieval_path': '/api/v2/manager/passive-evidence/' + row.id + '/file', 'private': True}


def sanitize_image(raw, content_type):
    if content_type not in ('image/jpeg', 'image/png'):
        raise HTTPException(422, 'Only JPEG and PNG inspection evidence is accepted')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as image:
                expected = 'JPEG' if content_type == 'image/jpeg' else 'PNG'
                if image.format != expected or getattr(image, 'n_frames', 1) != 1:
                    raise ValueError('Unsupported or mislabeled image')
                width, height = image.size
                if width > 1920 or height > 1080 or width * height > MAX_IMAGE_PIXELS:
                    raise ValueError('Image exceeds inspection evidence geometry')
                # Geometry is immutable: EXIF rotation is not silently applied,
                # and orientation tags are discarded along with all metadata.
                image.load()
                clean = Image.new('RGB', image.size)
                clean.paste(image.convert('RGB'))
                output = io.BytesIO()
                clean.save(output, format=expected, **({'quality': 90} if expected == 'JPEG' else {}))
                result = output.getvalue()
                if len(result) > 8 * 1024 * 1024:
                    raise ValueError('Sanitized image exceeds storage boundary')
                return result, content_type, width, height
    except (ValueError, OSError, UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise HTTPException(422, 'Invalid, unsafe or oversized inspection image') from None


@router.post('/integrations/passive-evidence', status_code=201, response_model=PassiveEvidenceIngestReceiptV2)
async def ingest_evidence(metadata: str = Form(..., max_length=MAX_METADATA), file: UploadFile = File(...), db=Depends(get_db), user=Depends(integrator)):
    if len(metadata.encode()) > MAX_METADATA:
        raise HTTPException(413, 'Evidence association metadata is too large')
    try:
        association = PassiveEvidenceAssociationV2.model_validate_json(metadata)
    except ValidationError:
        raise HTTPException(422, 'Invalid passive evidence association') from None
    session, binding, _, _ = active_session(db, user, association, 'passive_evidence')
    event = db.scalar(select(PassiveObservationV2).where(PassiveObservationV2.binding_id == binding.id, PassiveObservationV2.event_id == association.event_id))
    if not event:
        raise HTTPException(422, 'Submit the authorized observation before its evidence')
    value = association.model_dump(mode='json')
    for key in ('inspection_session_id', 'frame_id', 'captured_at', 'model', 'frame_sha256', 'property_id', 'robot_id', 'device_id'):
        if event.payload.get(key) != value[key]:
            raise HTTPException(409, 'Evidence does not match the immutable event, frame and model association')
    raw = await file.read(MAX_UPLOAD + 1)
    if not raw or len(raw) > MAX_UPLOAD:
        raise HTTPException(413, 'Inspection evidence must be nonempty and at most 2 MiB')
    original_hash = hashlib.sha256(raw).hexdigest()
    if original_hash != association.frame_sha256:
        raise HTTPException(409, 'Evidence bytes do not match the frame SHA-256')
    existing = db.scalar(select(PassiveEvidenceV2).where(PassiveEvidenceV2.observation_id == event.id))
    if existing:
        if existing.original_sha256 != original_hash or existing.association != value:
            raise HTTPException(409, 'Evidence association is immutable')
        return {'created': False, 'evidence': evidence_receipt(existing)}
    sanitized, media_type, width, height = sanitize_image(raw, file.content_type)
    if association.mask and (association.mask.width != width or association.mask.height != height):
        raise HTTPException(422, 'Mask dimensions must match the exact captured image')
    key = uid('PEV-') + ('.jpg' if media_type == 'image/jpeg' else '.png')
    directory = RUNTIME / 'passive-evidence-v2'
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = directory / key
    row = PassiveEvidenceV2(id=uid('PE-'), property_id=event.property_id, observation_id=event.id, storage_key=key,
        original_sha256=original_hash, sha256=hashlib.sha256(sanitized).hexdigest(), media_type=media_type,
        size=len(sanitized), width=width, height=height, association=value)
    try:
        with db.begin_nested():
            db.add(row); db.flush()
        with path.open('xb') as target:
            path.chmod(0o600)
            target.write(sanitized)
    except IntegrityError:
        raise HTTPException(409, 'Evidence was concurrently registered; retry the identical association') from None
    except OSError:
        path.unlink(missing_ok=True)
        raise HTTPException(503, 'Private evidence storage is unavailable') from None
    audit(db, event.property_id, user.id, 'passive_ai.evidence.received', row.id, {'observation_id': event.id, 'sha256': row.sha256})
    return {'created': True, 'evidence': evidence_receipt(row)}


@router.get('/manager/passive-observations', response_model=PassiveObservationPageV2)
def list_observations(property_id: str, limit: int = Query(50, ge=1, le=100), before: str | None = None, db=Depends(get_db), user=Depends(manager)):
    scope(db, user, property_id)
    query = select(PassiveObservationV2).where(PassiveObservationV2.property_id == property_id)
    if before:
        cursor = record(db, PassiveObservationV2, before, user)
        if cursor.property_id != property_id:
            raise HTTPException(404, 'Record not found')
        query = query.where((PassiveObservationV2.created_at < cursor.created_at) | ((PassiveObservationV2.created_at == cursor.created_at) & (PassiveObservationV2.id < cursor.id)))
    rows = list(db.scalars(query.order_by(PassiveObservationV2.created_at.desc(), PassiveObservationV2.id.desc()).limit(limit + 1)))
    return {'observations': [observation_view(db, row) for row in rows[:limit]], 'next_before': rows[limit-1].id if len(rows) > limit else None, 'server_time': now()}


@router.post('/manager/passive-observations/{observation_id}/review', response_model=PassiveObservationReceiptV2)
def review_observation(observation_id: str, payload: PassiveReviewV2, db=Depends(get_db), user=Depends(manager)):
    row = record(db, PassiveObservationV2, observation_id, user)
    from .inspection_maintenance import association
    if payload.decision == 'dismissed' and association(db, row):
        raise HTTPException(409, 'Maintenance was already confirmed for this observation. Review the linked work order instead')
    row.review = payload.decision
    row.review_reason = payload.reason
    row.reviewed_by = user.id
    row.reviewed_at = now()
    audit(db, row.property_id, user.id, 'passive_ai.observation.reviewed', row.id, {'decision': payload.decision, 'reason': payload.reason})
    return observation_view(db, row)


@router.get('/manager/passive-evidence/{evidence_id}/file')
def evidence_file(evidence_id: str, db=Depends(get_db), user=Depends(manager)):
    row = record(db, PassiveEvidenceV2, evidence_id, user)
    path = RUNTIME / 'passive-evidence-v2' / row.storage_key
    try:
        content = path.read_bytes()
    except OSError:
        raise HTTPException(404, 'Private evidence file is unavailable') from None
    if hashlib.sha256(content).hexdigest() != row.sha256:
        raise HTTPException(409, 'Private evidence integrity check failed')
    return Response(content, media_type=row.media_type, headers={'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff', 'Content-Disposition': 'inline; filename="inspection-evidence"'})
