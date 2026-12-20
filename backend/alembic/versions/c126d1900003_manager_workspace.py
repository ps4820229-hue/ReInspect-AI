"""Add production workspace marker and manager operational extensions."""
from alembic import op
import sqlalchemy as sa
revision='c126d1900003'
down_revision='682c20170544'
branch_labels=None
depends_on=None
def upgrade():
 op.create_table('workspace_state',sa.Column('id',sa.String(60),primary_key=True),sa.Column('value',sa.String(120),nullable=False))
 op.create_table('management_records',sa.Column('id',sa.String(100),primary_key=True),sa.Column('created_at',sa.String(40),nullable=False),sa.Column('property_id',sa.String(100),sa.ForeignKey('properties.id'),nullable=False),sa.Column('kind',sa.String(40),nullable=False),sa.Column('subject_id',sa.String(100),nullable=False),sa.Column('payload',sa.JSON(),nullable=False),sa.Column('updated_at',sa.String(40),nullable=False),sa.UniqueConstraint('property_id','kind','subject_id'))
 op.create_index('ix_management_records_property_id','management_records',['property_id']);op.create_index('ix_management_records_kind','management_records',['kind'])
def downgrade():
 op.drop_table('management_records');op.drop_table('workspace_state')
