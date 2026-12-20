"""Add passive device health integration without modifying robot records."""
from alembic import op
import sqlalchemy as sa
revision='c126d1900007'
down_revision='c126d1900006'
branch_labels=None
depends_on=None

def upgrade():
 op.create_table('telemetry_devices',
  sa.Column('id',sa.String(100),primary_key=True),
  sa.Column('property_id',sa.String(100),sa.ForeignKey('properties.id'),nullable=False),
  sa.Column('robot_id',sa.String(100),sa.ForeignKey('robots.id'),nullable=False),
  sa.Column('registered_by',sa.String(100),sa.ForeignKey('users.id'),nullable=False),
  sa.Column('created_at',sa.String(40),nullable=False))
 for field in ['property_id','robot_id']:op.create_index('ix_telemetry_devices_'+field,'telemetry_devices',[field])
 op.create_table('device_telemetry_readings',
  sa.Column('id',sa.String(100),primary_key=True),
  sa.Column('property_id',sa.String(100),sa.ForeignKey('properties.id'),nullable=False),
  sa.Column('robot_id',sa.String(100),sa.ForeignKey('robots.id'),nullable=False),
  sa.Column('device_id',sa.String(100),sa.ForeignKey('telemetry_devices.id'),nullable=False),
  sa.Column('event_id',sa.String(100),nullable=False),
  sa.Column('heartbeat_at',sa.String(40),nullable=False),
  sa.Column('received_at',sa.String(40),nullable=False),
  sa.Column('received_by',sa.String(100),sa.ForeignKey('users.id'),nullable=False),
  sa.Column('payload',sa.JSON(),nullable=False),
  sa.Column('payload_fingerprint',sa.String(64),nullable=False),
  sa.UniqueConstraint('device_id','event_id',name='uq_device_telemetry_event'))
 for field in ['property_id','robot_id','device_id','heartbeat_at']:op.create_index('ix_device_telemetry_readings_'+field,'device_telemetry_readings',[field])
 op.create_index('ix_device_health_latest','device_telemetry_readings',['robot_id','device_id','heartbeat_at','received_at'])

def downgrade():
 op.drop_table('device_telemetry_readings')
 op.drop_table('telemetry_devices')
