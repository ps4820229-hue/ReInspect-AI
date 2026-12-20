from sqlalchemy import String, Text, Float, Integer, Boolean, ForeignKey, JSON, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base, now, uid

class Identity:
    id: Mapped[str] = mapped_column(String(100), primary_key=True, default=uid)
    created_at: Mapped[str] = mapped_column(String(40), default=now)
class Scoped(Identity):
    property_id: Mapped[str] = mapped_column(ForeignKey('properties.id'), index=True)
class Property(Identity, Base):
    __tablename__='properties'
    name: Mapped[str] = mapped_column(String(160))
    settings: Mapped[dict] = mapped_column(JSON, default=dict)
class Role(Base):
    __tablename__='roles'
    id: Mapped[str] = mapped_column(String(30), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
class User(Identity, Base):
    __tablename__='users'
    username: Mapped[str | None] = mapped_column(String(80), unique=True, nullable=True)
    email: Mapped[str | None] = mapped_column(String(200), unique=True, nullable=True)
    mobile: Mapped[str | None] = mapped_column(String(24), nullable=True, unique=True)
    name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(ForeignKey('roles.id'))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    preferences: Mapped[dict] = mapped_column(JSON, default=dict)
class Building(Scoped, Base):
    __tablename__='buildings'
    name: Mapped[str] = mapped_column(String(160))
class Floor(Scoped, Base):
    __tablename__='floors'
    building_id: Mapped[str] = mapped_column(ForeignKey('buildings.id'))
    name: Mapped[str] = mapped_column(String(100))
    map_id: Mapped[str] = mapped_column(String(100))
    map_revision: Mapped[str] = mapped_column(String(40), default='1')
class Unit(Scoped, Base):
    __tablename__='units'
    floor_id: Mapped[str] = mapped_column(ForeignKey('floors.id'))
    name: Mapped[str] = mapped_column(String(100))
class Membership(Scoped, Base):
    __tablename__='memberships'
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'), index=True)
    unit_id: Mapped[str | None] = mapped_column(ForeignKey('units.id'), nullable=True)
    state: Mapped[str] = mapped_column(String(30), default='active', server_default='active')
    membership_type: Mapped[str] = mapped_column(String(30), default='tenant', server_default='tenant')
    access_policy: Mapped[str] = mapped_column(String(30), default='approval_required', server_default='approval_required')
    expires_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    approved_by: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    approved_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    contact_verified_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    contact_method: Mapped[str | None] = mapped_column(String(30), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    __table_args__=(UniqueConstraint('user_id','property_id'),)
class Session(Identity, Base):
    __tablename__='sessions'
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    expires_at: Mapped[str] = mapped_column(String(40))
class Zone(Scoped, Base):
    __tablename__='zones'
    floor_id: Mapped[str] = mapped_column(ForeignKey('floors.id'))
    name: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(40))
    polygon: Mapped[list] = mapped_column(JSON, default=list)
class Checkpoint(Scoped, Base):
    __tablename__='checkpoints'
    floor_id: Mapped[str] = mapped_column(ForeignKey('floors.id'))
    name: Mapped[str] = mapped_column(String(100))
    x: Mapped[float | None] = mapped_column(Float, nullable=True)
    y: Mapped[float | None] = mapped_column(Float, nullable=True)
    access_scope: Mapped[str] = mapped_column(String(30), default='shared', server_default='shared')
    unit_id: Mapped[str | None] = mapped_column(ForeignKey('units.id'), nullable=True, unique=True)
    yaw: Mapped[float] = mapped_column(Float, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
class Robot(Scoped, Base):
    __tablename__='robots'
    name: Mapped[str] = mapped_column(String(100))
    floor_id: Mapped[str] = mapped_column(ForeignKey('floors.id'))
    status: Mapped[str] = mapped_column(String(40), default='available')
    connection: Mapped[str] = mapped_column(String(30), default='online')
    battery: Mapped[float | None] = mapped_column(Float, nullable=True)
    x: Mapped[float | None] = mapped_column(Float, nullable=True)
    y: Mapped[float | None] = mapped_column(Float, nullable=True)
    yaw: Mapped[float | None] = mapped_column(Float, nullable=True)
    charging: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    last_seen: Mapped[str | None] = mapped_column(String(40), nullable=True)
    camera_available: Mapped[bool] = mapped_column(Boolean, default=True)
    requirements: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(30), default='simulated')
class Capability(Scoped, Base):
    __tablename__='capabilities'
    robot_id: Mapped[str] = mapped_column(ForeignKey('robots.id'))
    name: Mapped[str] = mapped_column(String(40))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    physical_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    __table_args__=(UniqueConstraint('robot_id','name'),)
class Telemetry(Scoped, Base):
    __tablename__='telemetry'
    robot_id: Mapped[str] = mapped_column(ForeignKey('robots.id'), index=True)
    payload: Mapped[dict] = mapped_column(JSON)
class Technician(Scoped, Base):
    __tablename__='technicians'
    user_id: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True, unique=True)
    employee_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    specialisation: Mapped[str] = mapped_column(String(160), default='', server_default='')
    employment_type: Mapped[str] = mapped_column(String(40), default='employee', server_default='employee')
    employment_expires_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    availability: Mapped[str] = mapped_column(String(20), default='available', server_default='available')
    __table_args__=(UniqueConstraint('property_id','employee_id'),)
    name: Mapped[str] = mapped_column(String(100))
    department: Mapped[str] = mapped_column(String(100))
    available: Mapped[bool] = mapped_column(Boolean, default=True)
class Evidence(Scoped, Base):
    __tablename__='evidence'
    owner_id: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    filename: Mapped[str] = mapped_column(String(200))
    media_type: Mapped[str] = mapped_column(String(80))
    sha256: Mapped[str] = mapped_column(String(64))
    source: Mapped[str] = mapped_column(String(30))
    size: Mapped[int] = mapped_column(Integer)
class Ticket(Scoped, Base):
    __tablename__='tickets'
    title: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(80))
    checkpoint_id: Mapped[str] = mapped_column(ForeignKey('checkpoints.id'))
    status: Mapped[str] = mapped_column(String(40), default='REPORTED', index=True)
    priority: Mapped[str] = mapped_column(String(20), default='normal')
    source: Mapped[str] = mapped_column(String(40))
    technician_id: Mapped[str | None] = mapped_column(ForeignKey('technicians.id'), nullable=True)
    original_evidence_id: Mapped[str | None] = mapped_column(ForeignKey('evidence.id'), nullable=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[str] = mapped_column(String(40), default=now)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    __mapper_args__={'version_id_col':revision}
class Complaint(Scoped, Base):
    __tablename__='complaints'
    resident_id: Mapped[str] = mapped_column(ForeignKey('users.id'), index=True)
    ticket_id: Mapped[str] = mapped_column(ForeignKey('tickets.id'))
    category: Mapped[str] = mapped_column(String(80))
    checkpoint_id: Mapped[str] = mapped_column(ForeignKey('checkpoints.id'))
    description: Mapped[str] = mapped_column(Text)
    evidence_id: Mapped[str | None] = mapped_column(ForeignKey('evidence.id'), nullable=True)
    scope: Mapped[str] = mapped_column(String(30), default='shared', server_default='shared')
    unit_id: Mapped[str | None] = mapped_column(ForeignKey('units.id'), nullable=True)
    additional_instructions: Mapped[str] = mapped_column(Text, default='', server_default='')
    attachment_ids: Mapped[list] = mapped_column(JSON, default=list, server_default='[]')
    submission_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    revision: Mapped[int] = mapped_column(Integer, default=1, server_default='1')
    __mapper_args__={'version_id_col':revision}
    status: Mapped[str] = mapped_column(String(40), default='new')
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
class Assignment(Scoped, Base):
    __tablename__='assignments'
    state: Mapped[str] = mapped_column(String(30), default='offered', server_default='offered')
    accepted_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    started_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    hold_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_exception_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_exception_by: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    revision: Mapped[int] = mapped_column(Integer, default=1, server_default='1')
    __mapper_args__={'version_id_col':revision}
    ticket_id: Mapped[str] = mapped_column(ForeignKey('tickets.id'))
    technician_id: Mapped[str] = mapped_column(ForeignKey('technicians.id'))
    assigned_by: Mapped[str] = mapped_column(ForeignKey('users.id'))
    completed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_id: Mapped[str | None] = mapped_column(ForeignKey('evidence.id'), nullable=True)
class TicketHistory(Scoped, Base):
    __tablename__='ticket_history'
    ticket_id: Mapped[str] = mapped_column(ForeignKey('tickets.id'), index=True)
    actor_id: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    from_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    to_status: Mapped[str] = mapped_column(String(40))
    reason: Mapped[str] = mapped_column(Text)
    evidence_id: Mapped[str | None] = mapped_column(ForeignKey('evidence.id'), nullable=True)
class Mission(Scoped, Base):
    __tablename__='missions'
    robot_id: Mapped[str] = mapped_column(ForeignKey('robots.id'))
    ticket_id: Mapped[str | None] = mapped_column(ForeignKey('tickets.id'), nullable=True)
    type: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(40), default='PENDING_APPROVAL', index=True)
    priority: Mapped[str] = mapped_column(String(20), default='normal')
    checkpoint_ids: Mapped[list] = mapped_column(JSON)
    map_id: Mapped[str] = mapped_column(String(100))
    map_revision: Mapped[str] = mapped_column(String(40))
    approved_by: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    started_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    completed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    route: Mapped[list] = mapped_column(JSON, default=list)
    progress: Mapped[float] = mapped_column(Float, default=0)
    source: Mapped[str] = mapped_column(String(30), default='simulated')
class MissionEvent(Scoped, Base):
    __tablename__='mission_events'
    mission_id: Mapped[str] = mapped_column(ForeignKey('missions.id'), index=True)
    kind: Mapped[str] = mapped_column(String(50))
    message: Mapped[str] = mapped_column(Text)
class Observation(Scoped, Base):
    __tablename__='observations'
    event_id: Mapped[str] = mapped_column(String(100), unique=True)
    robot_id: Mapped[str] = mapped_column(ForeignKey('robots.id'))
    mission_id: Mapped[str | None] = mapped_column(ForeignKey('missions.id'), nullable=True)
    ticket_id: Mapped[str | None] = mapped_column(ForeignKey('tickets.id'), nullable=True)
    evidence_id: Mapped[str | None] = mapped_column(ForeignKey('evidence.id'), nullable=True)
    checkpoint_id: Mapped[str] = mapped_column(ForeignKey('checkpoints.id'))
    category: Mapped[str] = mapped_column(String(80))
    payload: Mapped[dict] = mapped_column(JSON)
    payload_hash: Mapped[str] = mapped_column(String(64))
    review: Mapped[str] = mapped_column(String(40), default='pending')
class Verification(Scoped, Base):
    __tablename__='verifications'
    ticket_id: Mapped[str] = mapped_column(ForeignKey('tickets.id'))
    observation_id: Mapped[str | None] = mapped_column(ForeignKey('observations.id'), nullable=True)
    original_evidence_id: Mapped[str | None] = mapped_column(ForeignKey('evidence.id'), nullable=True)
    current_evidence_id: Mapped[str | None] = mapped_column(ForeignKey('evidence.id'), nullable=True)
    outcome: Mapped[str] = mapped_column(String(50))
    reasons: Mapped[list] = mapped_column(JSON)
    manager_decision: Mapped[str] = mapped_column(String(40), default='pending')
    manager_id: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    decision_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    source: Mapped[str] = mapped_column(String(30))
class CleaningSchedule(Scoped, Base):
    __tablename__='cleaning_schedules'
    zone_id: Mapped[str] = mapped_column(ForeignKey('zones.id'))
    name: Mapped[str] = mapped_column(String(120))
    time_of_day: Mapped[str] = mapped_column(String(5))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_queued_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
class CleaningRecord(Scoped, Base):
    __tablename__='cleaning_records'
    mission_id: Mapped[str] = mapped_column(ForeignKey('missions.id'))
    checkpoint_id: Mapped[str] = mapped_column(ForeignKey('checkpoints.id'))
    status: Mapped[str] = mapped_column(String(30))
    source: Mapped[str] = mapped_column(String(30), default='simulated')
class Notification(Scoped, Base):
    __tablename__='notifications'
    ticket_id: Mapped[str | None] = mapped_column(ForeignKey('tickets.id'), nullable=True)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'), index=True)
    complaint_id: Mapped[str | None] = mapped_column(ForeignKey('complaints.id'), nullable=True)
    message: Mapped[str] = mapped_column(Text)
    read: Mapped[bool] = mapped_column(Boolean, default=False)
    title: Mapped[str | None] = mapped_column(String(120), nullable=True)
    event_key: Mapped[str | None] = mapped_column(String(160), nullable=True)
    deleted_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    delete_batch: Mapped[str | None] = mapped_column(String(100), nullable=True)
    __table_args__=(UniqueConstraint('user_id','event_key'),)
class Feedback(Scoped, Base):
    __tablename__='feedback'
    complaint_id: Mapped[str] = mapped_column(ForeignKey('complaints.id'))
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    rating: Mapped[int] = mapped_column(Integer)
    comment: Mapped[str] = mapped_column(Text)
class AuditLog(Scoped, Base):
    __tablename__='audit_logs'
    actor_id: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    action: Mapped[str] = mapped_column(String(80))
    entity_id: Mapped[str] = mapped_column(String(100))
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
class SimulationConfig(Scoped, Base):
    __tablename__='simulation_config'
    obstacle_present: Mapped[bool] = mapped_column(Boolean, default=True)
    scenario: Mapped[str] = mapped_column(String(50), default='normal')
    speed: Mapped[float] = mapped_column(Float, default=4)

# Prevent concurrent observers or resident reports from creating two active work orders.
from sqlalchemy import Index
Index('uq_active_ticket_location_category',Ticket.property_id,Ticket.checkpoint_id,Ticket.category,unique=True,sqlite_where=Ticket.status.not_in(['CLOSED','REJECTED']),postgresql_where=Ticket.status.not_in(['CLOSED','REJECTED']))

class WorkspaceState(Base):
    __tablename__='workspace_state'
    id: Mapped[str] = mapped_column(String(60),primary_key=True)
    value: Mapped[str] = mapped_column(String(120))
class ManagementRecord(Scoped,Base):
    """Manager-only operational extensions with validated subject references."""
    __tablename__='management_records'
    kind: Mapped[str] = mapped_column(String(40),index=True)
    subject_id: Mapped[str] = mapped_column(String(100))
    payload: Mapped[dict] = mapped_column(JSON,default=dict)
    updated_at: Mapped[str] = mapped_column(String(40),default=now)
    __table_args__=(UniqueConstraint('property_id','kind','subject_id'),)


class ResidentInvitation(Scoped, Base):
    __tablename__='resident_invitations'
    unit_id: Mapped[str] = mapped_column(ForeignKey('units.id'))
    full_name: Mapped[str] = mapped_column(String(100))
    contact_kind: Mapped[str] = mapped_column(String(10))
    contact: Mapped[str] = mapped_column(String(200))
    membership_type: Mapped[str] = mapped_column(String(30))
    tenancy_expires_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    expires_at: Mapped[str] = mapped_column(String(40))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    pairing_hash: Mapped[str] = mapped_column(String(64), unique=True)
    state: Mapped[str] = mapped_column(String(30), default='pending')
    created_by: Mapped[str] = mapped_column(ForeignKey('users.id'))
    redeemed_by: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    redeemed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    revoked_at: Mapped[str | None] = mapped_column(String(40), nullable=True)

class ContactChallenge(Identity, Base):
    __tablename__='contact_challenges'
    purpose: Mapped[str] = mapped_column(String(30))
    contact: Mapped[str] = mapped_column(String(200))
    invitation_id: Mapped[str | None] = mapped_column(ForeignKey('resident_invitations.id'), nullable=True)
    worker_invitation_id: Mapped[str | None] = mapped_column(ForeignKey('worker_invitations.id'), nullable=True)
    user_id: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    code_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[str] = mapped_column(String(40))
    verified_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    used_at: Mapped[str | None] = mapped_column(String(40), nullable=True)

class ResidentMessage(Scoped, Base):
    __tablename__='resident_messages'
    complaint_id: Mapped[str | None] = mapped_column(ForeignKey('complaints.id'), nullable=True, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'), index=True)
    actor_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    kind: Mapped[str] = mapped_column(String(40))
    text: Mapped[str] = mapped_column(Text)
    attachment_ids: Mapped[list] = mapped_column(JSON, default=list)
    event_key: Mapped[str | None] = mapped_column(String(160), unique=True, nullable=True)

class PropertyAnnouncement(Scoped, Base):
    __tablename__='property_announcements'
    title: Mapped[str] = mapped_column(String(150))
    body: Mapped[str] = mapped_column(Text)
    published_by: Mapped[str] = mapped_column(ForeignKey('users.id'))
    expires_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class WorkerInvitation(Scoped, Base):
    __tablename__='worker_invitations'
    technician_id: Mapped[str] = mapped_column(ForeignKey('technicians.id'))
    full_name: Mapped[str] = mapped_column(String(100))
    contact_kind: Mapped[str] = mapped_column(String(10))
    contact: Mapped[str] = mapped_column(String(200))
    employment_expires_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    expires_at: Mapped[str] = mapped_column(String(40))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    pairing_hash: Mapped[str] = mapped_column(String(64), unique=True)
    state: Mapped[str] = mapped_column(String(30), default='pending')
    created_by: Mapped[str] = mapped_column(ForeignKey('users.id'))
    redeemed_by: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    redeemed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    revoked_at: Mapped[str | None] = mapped_column(String(40), nullable=True)

class WorkerUpdate(Scoped, Base):
    __tablename__='worker_updates'
    assignment_id: Mapped[str] = mapped_column(ForeignKey('assignments.id'), index=True)
    ticket_id: Mapped[str] = mapped_column(ForeignKey('tickets.id'), index=True)
    technician_id: Mapped[str] = mapped_column(ForeignKey('technicians.id'))
    actor_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    kind: Mapped[str] = mapped_column(String(40))
    note: Mapped[str] = mapped_column(Text)
    evidence_ids: Mapped[list] = mapped_column(JSON, default=list)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    submission_key: Mapped[str | None] = mapped_column(String(160), unique=True, nullable=True)
    payload_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)

class SupportRequest(Scoped, Base):
    __tablename__='support_requests'
    submission_key: Mapped[str | None] = mapped_column(String(160), unique=True, nullable=True)
    payload_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    assignment_id: Mapped[str | None] = mapped_column(ForeignKey('assignments.id'), index=True, nullable=True)
    ticket_id: Mapped[str | None] = mapped_column(ForeignKey('tickets.id'), index=True, nullable=True)
    technician_id: Mapped[str | None] = mapped_column(ForeignKey('technicians.id'), nullable=True)
    requested_by: Mapped[str] = mapped_column(ForeignKey('users.id'))
    kind: Mapped[str] = mapped_column(String(30))
    items: Mapped[list] = mapped_column(JSON, default=list)
    reason: Mapped[str] = mapped_column(Text)
    urgency: Mapped[str] = mapped_column(String(20), default='normal')
    evidence_id: Mapped[str | None] = mapped_column(ForeignKey('evidence.id'), nullable=True)
    destination_checkpoint_id: Mapped[str | None] = mapped_column(ForeignKey('checkpoints.id'), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default='REQUESTED')
    manager_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_by: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    updated_at: Mapped[str] = mapped_column(String(40), default=now)
    revision: Mapped[int] = mapped_column(Integer, default=1, server_default='1')
    __mapper_args__={'version_id_col':revision}

class ReinspectionRequest(Scoped, Base):
    __tablename__='reinspection_requests'
    ticket_id: Mapped[str] = mapped_column(ForeignKey('tickets.id'), index=True)
    assignment_id: Mapped[str] = mapped_column(ForeignKey('assignments.id'))
    repair_update_id: Mapped[str] = mapped_column(ForeignKey('worker_updates.id'), unique=True)
    method: Mapped[str] = mapped_column(String(20))
    eligibility_reasons: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(30), default='pending_manager')
    reviewed_by: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    reviewed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
