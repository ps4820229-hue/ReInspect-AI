"""Bounded workflow request schedules and genuine independent material requests."""
from alembic import op
import sqlalchemy as sa
revision='c126d1900012'
down_revision='c126d1900011'
branch_labels=None
depends_on=None

def identity():
 return [sa.Column('id',sa.String(100),primary_key=True),sa.Column('created_at',sa.String(40),nullable=False),sa.Column('property_id',sa.String(100),sa.ForeignKey('properties.id'),nullable=False)]

def upgrade():
 # Existing task-linked requests retain every original FK and value. A routine
 # replenishment has no invented complaint, ticket or assignment relationship.
 with op.batch_alter_table('support_requests') as batch:
  for column in ('assignment_id','ticket_id','technician_id'):batch.alter_column(column,existing_type=sa.String(100),nullable=True)
 op.create_table('workflow_schedules',*identity(),sa.Column('name',sa.String(160),nullable=False),sa.Column('kind',sa.String(40),nullable=False),sa.Column('timezone',sa.String(80),nullable=False),sa.Column('status',sa.String(30),nullable=False),sa.Column('robot_id',sa.String(100),sa.ForeignKey('robots.id'),nullable=True),sa.Column('floor_id',sa.String(100),sa.ForeignKey('floors.id'),nullable=False),sa.Column('map_id',sa.String(100),nullable=False),sa.Column('map_revision',sa.String(40),nullable=False),sa.Column('rules',sa.JSON(),nullable=False),sa.Column('template',sa.JSON(),nullable=False),sa.Column('created_by',sa.String(100),sa.ForeignKey('users.id'),nullable=False),sa.Column('reason',sa.String(2000),nullable=False),sa.Column('revision',sa.Integer(),nullable=False))
 op.create_table('workflow_occurrences',*identity(),sa.Column('schedule_id',sa.String(100),sa.ForeignKey('workflow_schedules.id'),nullable=False),sa.Column('ordinal',sa.Integer(),nullable=False),sa.Column('planned_at',sa.String(40),nullable=False),sa.Column('status',sa.String(30),nullable=False),sa.Column('mission_id',sa.String(100),sa.ForeignKey('missions.id'),nullable=True,unique=True),sa.Column('delivery_ids',sa.JSON(),nullable=False),sa.Column('reason',sa.String(2000),nullable=False),sa.UniqueConstraint('schedule_id','ordinal'))
 for table in ('workflow_schedules','workflow_occurrences'):op.create_index('ix_'+table+'_property_id',table,['property_id'])
 op.create_index('ix_workflow_occurrences_schedule_id','workflow_occurrences',['schedule_id'])

def downgrade():
 raise RuntimeError('Restore a verified backup; independently requested materials and schedule history must not be removed.')
