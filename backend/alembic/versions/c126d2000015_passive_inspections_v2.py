"""Add isolated manager-authorized passive AI inspection records (no active workflow)."""
from alembic import op
import sqlalchemy as sa
revision = 'c126d2000015'
down_revision = 'c126d2000014'
branch_labels = None
depends_on = None


def identity():
    return [sa.Column('id', sa.String(100), primary_key=True), sa.Column('created_at', sa.String(40), nullable=False), sa.Column('property_id', sa.String(100), sa.ForeignKey('properties.id'), nullable=False)]


def upgrade():
    op.create_table('passive_inspection_sessions_v2', *identity(),
        sa.Column('binding_id', sa.String(100), sa.ForeignKey('integration_device_bindings_v2.id'), nullable=False),
        sa.Column('binding_revision', sa.Integer(), nullable=False),
        sa.Column('robot_id', sa.String(100), sa.ForeignKey('robots.id'), nullable=False), sa.Column('device_id', sa.String(100), nullable=False),
        sa.Column('authorized_by', sa.String(100), sa.ForeignKey('users.id'), nullable=False), sa.Column('expires_at', sa.String(40), nullable=False),
        sa.Column('reason', sa.String(2000), nullable=False), sa.Column('unlocalized_capture_allowed', sa.Boolean(), nullable=False),
        sa.Column('privacy_digest', sa.String(64), nullable=False), sa.Column('revoked_at', sa.String(40), nullable=True))
    op.create_table('passive_observations_v2', *identity(),
        sa.Column('binding_id', sa.String(100), sa.ForeignKey('integration_device_bindings_v2.id'), nullable=False),
        sa.Column('inspection_session_id', sa.String(100), sa.ForeignKey('passive_inspection_sessions_v2.id'), nullable=False),
        sa.Column('event_id', sa.String(100), nullable=False), sa.Column('robot_id', sa.String(100), sa.ForeignKey('robots.id'), nullable=False),
        sa.Column('frame_id', sa.String(100), nullable=False), sa.Column('model_key', sa.String(64), nullable=False), sa.Column('captured_at', sa.String(40), nullable=False), sa.Column('received_at', sa.String(40), nullable=False),
        sa.Column('payload', sa.JSON(), nullable=False), sa.Column('payload_hash', sa.String(64), nullable=False), sa.Column('review', sa.String(40), nullable=False),
        sa.Column('review_reason', sa.Text(), nullable=True), sa.Column('reviewed_by', sa.String(100), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('reviewed_at', sa.String(40), nullable=True), sa.UniqueConstraint('binding_id', 'event_id'), sa.UniqueConstraint('binding_id', 'frame_id', 'model_key'))
    op.create_table('passive_evidence_v2', *identity(),
        sa.Column('observation_id', sa.String(100), sa.ForeignKey('passive_observations_v2.id'), nullable=False, unique=True),
        sa.Column('storage_key', sa.String(120), nullable=False, unique=True), sa.Column('original_sha256', sa.String(64), nullable=False),
        sa.Column('sha256', sa.String(64), nullable=False), sa.Column('media_type', sa.String(80), nullable=False), sa.Column('size', sa.Integer(), nullable=False),
        sa.Column('width', sa.Integer(), nullable=False), sa.Column('height', sa.Integer(), nullable=False), sa.Column('association', sa.JSON(), nullable=False))
    for table in ('passive_inspection_sessions_v2', 'passive_observations_v2', 'passive_evidence_v2'):
        op.create_index('ix_' + table + '_property_id', table, ['property_id'])
    op.create_index('ix_passive_inspection_sessions_v2_binding_id', 'passive_inspection_sessions_v2', ['binding_id'])


def downgrade():
    # These additive tables have no incoming references from pre-v2 data. An
    # operator must archive private files/history before explicitly downgrading.
    op.drop_index('ix_passive_inspection_sessions_v2_binding_id', table_name='passive_inspection_sessions_v2')
    for table in ('passive_evidence_v2', 'passive_observations_v2', 'passive_inspection_sessions_v2'):
        op.drop_index('ix_' + table + '_property_id', table_name=table)
        op.drop_table(table)
