"""Additive passive observations; deliberately separate from active inspection/tickets."""
from sqlalchemy import String, Text, Boolean, JSON, ForeignKey, UniqueConstraint, Integer
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
from .models import Scoped


class PassiveInspectionSessionV2(Scoped, Base):
    __tablename__ = 'passive_inspection_sessions_v2'
    binding_id: Mapped[str] = mapped_column(ForeignKey('integration_device_bindings_v2.id'), index=True)
    binding_revision: Mapped[int] = mapped_column(Integer)
    robot_id: Mapped[str] = mapped_column(ForeignKey('robots.id'))
    device_id: Mapped[str] = mapped_column(String(100))
    authorized_by: Mapped[str] = mapped_column(ForeignKey('users.id'))
    expires_at: Mapped[str] = mapped_column(String(40))
    reason: Mapped[str] = mapped_column(String(2000))
    unlocalized_capture_allowed: Mapped[bool] = mapped_column(Boolean, default=False)
    privacy_digest: Mapped[str] = mapped_column(String(64))
    revoked_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class PassiveObservationV2(Scoped, Base):
    __tablename__ = 'passive_observations_v2'
    binding_id: Mapped[str] = mapped_column(ForeignKey('integration_device_bindings_v2.id'))
    inspection_session_id: Mapped[str] = mapped_column(ForeignKey('passive_inspection_sessions_v2.id'))
    event_id: Mapped[str] = mapped_column(String(100))
    robot_id: Mapped[str] = mapped_column(ForeignKey('robots.id'))
    frame_id: Mapped[str] = mapped_column(String(100))
    model_key: Mapped[str] = mapped_column(String(64))
    captured_at: Mapped[str] = mapped_column(String(40))
    received_at: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict] = mapped_column(JSON)
    payload_hash: Mapped[str] = mapped_column(String(64))
    review: Mapped[str] = mapped_column(String(40), default='pending')
    review_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    reviewed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    __table_args__ = (UniqueConstraint('binding_id', 'event_id'), UniqueConstraint('binding_id', 'frame_id', 'model_key'))


class PassiveEvidenceV2(Scoped, Base):
    __tablename__ = 'passive_evidence_v2'
    observation_id: Mapped[str] = mapped_column(ForeignKey('passive_observations_v2.id'), unique=True)
    storage_key: Mapped[str] = mapped_column(String(120), unique=True)
    original_sha256: Mapped[str] = mapped_column(String(64))
    sha256: Mapped[str] = mapped_column(String(64))
    media_type: Mapped[str] = mapped_column(String(80))
    size: Mapped[int] = mapped_column(Integer)
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    association: Mapped[dict] = mapped_column(JSON)
