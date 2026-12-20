"""Resident approvals, private locations, conversations and reversible alerts.

Legacy memberships remain active; no credentials or business records are removed.
SQLite table rebuilds require foreign-key checks to be suspended on the migration
connection only, then fully validated. See env.py.
"""
from alembic import op
import sqlalchemy as sa
revision='c126d1900004'
down_revision='c126d1900003'
branch_labels=None
depends_on=None

def upgrade():
 with op.batch_alter_table('users') as b:
  b.alter_column('email',existing_type=sa.String(200),nullable=True)
  b.add_column(sa.Column('mobile',sa.String(24),nullable=True))
  b.create_unique_constraint('uq_users_mobile',['mobile'])
 with op.batch_alter_table('memberships') as b:
  for col in [sa.Column('state',sa.String(30),nullable=False,server_default='active'),sa.Column('membership_type',sa.String(30),nullable=False,server_default='tenant'),sa.Column('expires_at',sa.String(40)),sa.Column('approved_by',sa.String(100)),sa.Column('approved_at',sa.String(40)),sa.Column('contact_verified_at',sa.String(40)),sa.Column('contact_method',sa.String(30)),sa.Column('rejection_reason',sa.Text())]:b.add_column(col)
  b.create_foreign_key('fk_memberships_approved_by','users',['approved_by'],['id'])
 with op.batch_alter_table('checkpoints') as b:
  b.alter_column('x',existing_type=sa.Float(),nullable=True);b.alter_column('y',existing_type=sa.Float(),nullable=True)
  b.add_column(sa.Column('access_scope',sa.String(30),nullable=False,server_default='shared'));b.add_column(sa.Column('unit_id',sa.String(100)))
  b.create_foreign_key('fk_checkpoints_unit','units',['unit_id'],['id']);b.create_unique_constraint('uq_checkpoints_unit',['unit_id'])
 with op.batch_alter_table('complaints') as b:
  for col in [sa.Column('scope',sa.String(30),nullable=False,server_default='shared'),sa.Column('unit_id',sa.String(100)),sa.Column('additional_instructions',sa.Text(),nullable=False,server_default=''),sa.Column('attachment_ids',sa.JSON(),nullable=False,server_default='[]'),sa.Column('submission_fingerprint',sa.String(64)),sa.Column('revision',sa.Integer(),nullable=False,server_default='1')]:b.add_column(col)
  b.create_foreign_key('fk_complaints_unit','units',['unit_id'],['id'])
 with op.batch_alter_table('notifications') as b:
  for col in [sa.Column('title',sa.String(120)),sa.Column('event_key',sa.String(160)),sa.Column('deleted_at',sa.String(40)),sa.Column('delete_batch',sa.String(100))]:b.add_column(col)
  b.create_unique_constraint('uq_notifications_user_event',['user_id','event_key'])
 identity=[lambda:sa.Column('id',sa.String(100),primary_key=True),lambda:sa.Column('created_at',sa.String(40),nullable=False)]
 def scoped():return [f() for f in identity]+[sa.Column('property_id',sa.String(100),sa.ForeignKey('properties.id'),nullable=False)]
 op.create_table('resident_invitations',*scoped(),sa.Column('unit_id',sa.String(100),sa.ForeignKey('units.id'),nullable=False),sa.Column('full_name',sa.String(100),nullable=False),sa.Column('contact_kind',sa.String(10),nullable=False),sa.Column('contact',sa.String(200),nullable=False),sa.Column('membership_type',sa.String(30),nullable=False),sa.Column('tenancy_expires_at',sa.String(40)),sa.Column('expires_at',sa.String(40),nullable=False),sa.Column('token_hash',sa.String(64),unique=True,nullable=False),sa.Column('pairing_hash',sa.String(64),unique=True,nullable=False),sa.Column('state',sa.String(30),nullable=False),sa.Column('created_by',sa.String(100),sa.ForeignKey('users.id'),nullable=False),sa.Column('redeemed_by',sa.String(100),sa.ForeignKey('users.id')),sa.Column('redeemed_at',sa.String(40)),sa.Column('revoked_at',sa.String(40)))
 op.create_table('contact_challenges',*[f() for f in identity],sa.Column('purpose',sa.String(30),nullable=False),sa.Column('contact',sa.String(200),nullable=False),sa.Column('invitation_id',sa.String(100),sa.ForeignKey('resident_invitations.id')),sa.Column('user_id',sa.String(100),sa.ForeignKey('users.id')),sa.Column('code_hash',sa.String(64),nullable=False),sa.Column('expires_at',sa.String(40),nullable=False),sa.Column('verified_at',sa.String(40)),sa.Column('used_at',sa.String(40)))
 op.create_table('resident_messages',*scoped(),sa.Column('complaint_id',sa.String(100),sa.ForeignKey('complaints.id')),sa.Column('user_id',sa.String(100),sa.ForeignKey('users.id'),nullable=False),sa.Column('actor_id',sa.String(100),sa.ForeignKey('users.id'),nullable=False),sa.Column('kind',sa.String(40),nullable=False),sa.Column('text',sa.Text(),nullable=False),sa.Column('attachment_ids',sa.JSON(),nullable=False),sa.Column('event_key',sa.String(160),unique=True))
 op.create_table('property_announcements',*scoped(),sa.Column('title',sa.String(150),nullable=False),sa.Column('body',sa.Text(),nullable=False),sa.Column('published_by',sa.String(100),sa.ForeignKey('users.id'),nullable=False),sa.Column('expires_at',sa.String(40)),sa.Column('active',sa.Boolean(),nullable=False))
 for table in ['resident_invitations','resident_messages','property_announcements']:op.create_index('ix_'+table+'_property_id',table,['property_id'])
 op.create_index('ix_resident_messages_user_id','resident_messages',['user_id']);op.create_index('ix_resident_messages_complaint_id','resident_messages',['complaint_id'])

def downgrade():
 raise RuntimeError('Restore the pre-migration backup for rollback; resident approval/history data must not be silently discarded.')
