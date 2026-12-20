"""Read-only raw laser and localization reports; existing records are untouched."""
from alembic import op
import sqlalchemy as sa

revision = 'c126d2000014'
down_revision = 'c126d2000013'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('integration_sensor_streams_v2',
        sa.Column('id', sa.String(100), primary_key=True),
        sa.Column('property_id', sa.String(100), sa.ForeignKey('properties.id'), nullable=False),
        sa.Column('robot_id', sa.String(100), sa.ForeignKey('robots.id'), nullable=False),
        sa.Column('device_id', sa.String(100), nullable=False), sa.Column('kind', sa.String(30), nullable=False),
        sa.Column('boot_id', sa.String(100), nullable=False), sa.Column('sequence', sa.BigInteger(), nullable=False),
        sa.Column('captured_at', sa.String(40), nullable=False), sa.Column('received_at', sa.String(40), nullable=False),
        sa.Column('revision', sa.Integer(), nullable=False),
        sa.UniqueConstraint('device_id', 'kind', name='uq_sensor_stream_v2'))
    for key in ('property_id', 'robot_id'):
        op.create_index('ix_integration_sensor_streams_v2_'+key, 'integration_sensor_streams_v2', [key])
    op.create_table('integration_sensor_boots_v2',
        sa.Column('id', sa.String(100), primary_key=True),
        sa.Column('stream_id', sa.String(100), sa.ForeignKey('integration_sensor_streams_v2.id'), nullable=False),
        sa.Column('boot_id', sa.String(100), nullable=False), sa.Column('created_at', sa.String(40), nullable=False),
        sa.UniqueConstraint('stream_id', 'boot_id', name='uq_sensor_boot_v2'))
    op.create_index('ix_integration_sensor_boots_v2_stream_id', 'integration_sensor_boots_v2', ['stream_id'])
    op.create_table('integration_sensor_packets_v2',
        sa.Column('id', sa.String(100), primary_key=True),
        sa.Column('stream_id', sa.String(100), sa.ForeignKey('integration_sensor_streams_v2.id'), nullable=False),
        sa.Column('event_id', sa.String(100), nullable=False), sa.Column('boot_id', sa.String(100), nullable=False),
        sa.Column('sequence', sa.BigInteger(), nullable=False), sa.Column('captured_at', sa.String(40), nullable=False),
        sa.Column('received_at', sa.String(40), nullable=False),
        sa.Column('received_by', sa.String(100), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('fingerprint', sa.String(64), nullable=False), sa.Column('payload', sa.JSON(none_as_null=True), nullable=True),
        sa.Column('reception_rate_hz', sa.Float(), nullable=True),
        sa.UniqueConstraint('stream_id', 'event_id', name='uq_sensor_event_v2'),
        sa.UniqueConstraint('stream_id', 'boot_id', 'sequence', name='uq_sensor_sequence_v2'))
    op.create_index('ix_integration_sensor_packets_v2_stream_id', 'integration_sensor_packets_v2', ['stream_id'])
    op.create_index('ix_sensor_packet_recent_v2', 'integration_sensor_packets_v2', ['stream_id', 'received_at'])


def downgrade():
    # Only new integration tables are removed. Export their history first if
    # required; no v1 record, permission, map, robot or authentication changes.
    op.drop_table('integration_sensor_packets_v2')
    op.drop_table('integration_sensor_boots_v2')
    op.drop_table('integration_sensor_streams_v2')
