"""Make approval requirements explicit while preserving genuine legacy access.

No contact is marked verified by migration. Existing memberships predating the
invitation workflow retain an explicit legacy policy; newly configured accounts
with no contact verification remain pending, preserving every account and record.
"""
from alembic import op
import sqlalchemy as sa
revision='c126d1900009'
down_revision='c126d1900008'
branch_labels=None
depends_on=None

def upgrade():
 with op.batch_alter_table('memberships') as b:
  b.add_column(sa.Column('access_policy',sa.String(30),nullable=False,server_default='approval_required'))
 bind=op.get_bind()
 # Legacy active memberships have neither a recorded approval nor a submitted
 # invitation or explicit local-account creation. Never grandfather those paths.
 bind.execute(sa.text("""UPDATE memberships SET access_policy='legacy_existing'
 WHERE state='active' AND approved_by IS NULL AND approved_at IS NULL
 AND NOT EXISTS (SELECT 1 FROM resident_invitations i WHERE i.redeemed_by=memberships.user_id AND i.property_id=memberships.property_id)
 AND NOT EXISTS (SELECT 1 FROM worker_invitations i WHERE i.redeemed_by=memberships.user_id AND i.property_id=memberships.property_id)
 AND NOT EXISTS (SELECT 1 FROM audit_logs a WHERE a.entity_id=memberships.user_id AND a.property_id=memberships.property_id AND a.action='account.local_access_created')"""))
 bind.execute(sa.text("""UPDATE memberships SET state='pending_contact'
 WHERE state='active' AND access_policy='approval_required' AND contact_verified_at IS NULL
 AND user_id IN (SELECT id FROM users WHERE role IN ('resident','worker'))"""))
 bind.execute(sa.text("""UPDATE memberships SET state='pending_approval'
 WHERE state='active' AND access_policy='approval_required' AND (approved_at IS NULL OR approved_by IS NULL)
 AND user_id IN (SELECT id FROM users WHERE role IN ('resident','worker'))"""))

def downgrade():
 raise RuntimeError('Restore a verified pre-migration backup; approval provenance must not be discarded.')
