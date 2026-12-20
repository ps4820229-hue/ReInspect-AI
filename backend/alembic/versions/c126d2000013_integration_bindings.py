"""Explicit device authority, no changes to existing roles or records."""
from alembic import op
import sqlalchemy as sa
revision='c126d2000013'
down_revision='c126d1900012'
branch_labels=None
depends_on=None

def upgrade():
 op.create_table('integration_device_bindings_v2',
  sa.Column('id',sa.String(100),primary_key=True),
  sa.Column('property_id',sa.String(100),sa.ForeignKey('properties.id'),nullable=False),
  sa.Column('robot_id',sa.String(100),sa.ForeignKey('robots.id'),nullable=False),
  sa.Column('device_id',sa.String(100),nullable=False,unique=True),
  sa.Column('integration_user_id',sa.String(100),sa.ForeignKey('users.id'),nullable=False),
  sa.Column('capabilities',sa.JSON(),nullable=False),sa.Column('active',sa.Boolean(),nullable=False),
  sa.Column('expires_at',sa.String(40),nullable=False),
  sa.Column('created_by',sa.String(100),sa.ForeignKey('users.id'),nullable=False),
  sa.Column('created_at',sa.String(40),nullable=False),sa.Column('updated_at',sa.String(40),nullable=False),
  sa.Column('revision',sa.Integer(),nullable=False))
 for field in ['property_id','robot_id']:op.create_index('ix_integration_device_bindings_v2_'+field,'integration_device_bindings_v2',[field])

def downgrade():
 op.drop_table('integration_device_bindings_v2')
