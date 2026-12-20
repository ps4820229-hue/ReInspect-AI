"""Add scoped administrator drafts without changing existing application records."""
from alembic import op
import sqlalchemy as sa
revision='c126d1900010'
down_revision='c126d1900009'
branch_labels=None
depends_on=None

def identity():
    return [sa.Column('id',sa.String(100),primary_key=True),
            sa.Column('created_at',sa.String(40),nullable=False),
            sa.Column('property_id',sa.String(100),sa.ForeignKey('properties.id'),nullable=False)]

def upgrade():
    op.create_table('admin_map_versions',*identity(),
        sa.Column('floor_id',sa.String(100),sa.ForeignKey('floors.id'),nullable=False),
        sa.Column('map_id',sa.String(100),nullable=False),
        sa.Column('map_revision',sa.String(40),nullable=False,unique=True),
        sa.Column('name',sa.String(160),nullable=False),
        sa.Column('status',sa.String(20),nullable=False),
        sa.Column('revision',sa.Integer(),nullable=False),
        sa.Column('geometry',sa.JSON(),nullable=False),
        sa.Column('points',sa.JSON(),nullable=False),
        sa.Column('image_filename',sa.String(100),nullable=False),
        sa.Column('created_by',sa.String(100),sa.ForeignKey('users.id'),nullable=False),
        sa.Column('published_by',sa.String(100),sa.ForeignKey('users.id'),nullable=True),
        sa.Column('published_at',sa.String(40),nullable=True))
    op.create_table('admin_workflows',*identity(),
        sa.Column('floor_id',sa.String(100),sa.ForeignKey('floors.id'),nullable=False),
        sa.Column('name',sa.String(160),nullable=False),
        sa.Column('kind',sa.String(40),nullable=False),
        sa.Column('map_id',sa.String(100),nullable=False),
        sa.Column('map_revision',sa.String(40),nullable=False),
        sa.Column('checkpoint_ids',sa.JSON(),nullable=False),
        sa.Column('status',sa.String(20),nullable=False),
        sa.Column('errors',sa.JSON(),nullable=False),
        sa.Column('revision',sa.Integer(),nullable=False),
        sa.Column('created_by',sa.String(100),sa.ForeignKey('users.id'),nullable=False),
        sa.Column('validated_at',sa.String(40),nullable=True))
    op.create_table('admin_settings',*identity(),
        sa.Column('group',sa.String(40),nullable=False),
        sa.Column('values',sa.JSON(),nullable=False),
        sa.Column('revision',sa.Integer(),nullable=False),
        sa.Column('updated_at',sa.String(40),nullable=False),
        sa.UniqueConstraint('property_id','group'))
    for table in ('admin_map_versions','admin_workflows','admin_settings'):
        op.create_index('ix_'+table+'_property_id',table,['property_id'])
    op.create_index('ix_admin_map_versions_floor_id','admin_map_versions',['floor_id'])
    # A role definition grants no user access. Provisioning is an explicit local operator action.
    bind=op.get_bind()
    if not bind.execute(sa.text("SELECT id FROM roles WHERE id='admin'")).first():
        bind.execute(sa.text("INSERT INTO roles(id,name) VALUES ('admin','Administrator')"))

def downgrade():
    raise RuntimeError('Restore a verified backup; map publication history must be preserved.')
