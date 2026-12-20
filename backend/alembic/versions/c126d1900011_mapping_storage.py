"""Map lifecycle metadata and disconnected mapping session preparation."""
from alembic import op
import sqlalchemy as sa
revision='c126d1900011'
down_revision='c126d1900010'
branch_labels=None
depends_on=None

def upgrade():
    op.add_column('admin_map_versions',sa.Column('description',sa.Text(),nullable=False,server_default=''))
    op.add_column('admin_map_versions',sa.Column('source_version_id',sa.String(100),nullable=True))
    op.add_column('admin_map_versions',sa.Column('archived_from',sa.String(20),nullable=True))
    # env.py disables SQLite FK enforcement only for the migration connection,
    # validates the completed graph and restores enforcement before returning.
    # A named batch constraint works on both SQLite and PostgreSQL and matches
    # the ORM's self-reference without inventing lineage for historical rows.
    with op.batch_alter_table('admin_map_versions') as batch:
        batch.create_foreign_key('fk_admin_map_versions_source_version_id','admin_map_versions',['source_version_id'],['id'])
    op.create_table('mapping_sessions',
        sa.Column('id',sa.String(100),primary_key=True),sa.Column('created_at',sa.String(40),nullable=False),
        sa.Column('property_id',sa.String(100),sa.ForeignKey('properties.id'),nullable=False),
        sa.Column('floor_id',sa.String(100),sa.ForeignKey('floors.id'),nullable=False),
        sa.Column('robot_id',sa.String(100),sa.ForeignKey('robots.id'),nullable=True),
        sa.Column('map_version_id',sa.String(100),sa.ForeignKey('admin_map_versions.id'),nullable=True),
        sa.Column('status',sa.String(30),nullable=False),sa.Column('created_by',sa.String(100),sa.ForeignKey('users.id'),nullable=False),
        sa.Column('revision',sa.Integer(),nullable=False),sa.Column('updated_at',sa.String(40),nullable=False))
    op.create_index('ix_mapping_sessions_property_id','mapping_sessions',['property_id'])
    op.create_index('uq_mapping_session_prepared_floor','mapping_sessions',['floor_id'],unique=True,
        sqlite_where=sa.text("status = 'prepared'"),postgresql_where=sa.text("status = 'prepared'"))

def downgrade():
    raise RuntimeError('Restore a verified backup; map and session history must be preserved.')
