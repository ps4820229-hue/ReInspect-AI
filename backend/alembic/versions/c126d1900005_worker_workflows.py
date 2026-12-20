"""Extend existing technicians/assignments with approved worker access and repair progress."""
from alembic import op
import sqlalchemy as sa
revision='c126d1900005'
down_revision='c126d1900004'
branch_labels=None
depends_on=None

def upgrade():
 op.execute("INSERT INTO roles (id,name) SELECT 'worker','Worker' WHERE NOT EXISTS (SELECT 1 FROM roles WHERE id='worker')")
 with op.batch_alter_table('technicians') as b:
  for c in [sa.Column('user_id',sa.String(100)),sa.Column('employee_id',sa.String(80)),sa.Column('specialisation',sa.String(160),nullable=False,server_default=''),sa.Column('employment_type',sa.String(40),nullable=False,server_default='employee'),sa.Column('employment_expires_at',sa.String(40)),sa.Column('availability',sa.String(20),nullable=False,server_default='available')]:b.add_column(c)
  b.create_foreign_key('fk_technicians_user','users',['user_id'],['id']);b.create_unique_constraint('uq_technicians_user',['user_id']);b.create_unique_constraint('uq_technicians_property_employee',['property_id','employee_id'])
 with op.batch_alter_table('assignments') as b:
  for c in [sa.Column('state',sa.String(30),nullable=False,server_default='offered'),sa.Column('accepted_at',sa.String(40)),sa.Column('started_at',sa.String(40)),sa.Column('hold_reason',sa.Text()),sa.Column('evidence_exception_reason',sa.Text()),sa.Column('evidence_exception_by',sa.String(100)),sa.Column('revision',sa.Integer(),nullable=False,server_default='1')]:b.add_column(c)
  b.create_foreign_key('fk_assignments_evidence_exception_by','users',['evidence_exception_by'],['id'])
 # Preserve historical completion rather than treating legacy repairs as new offers.
 op.execute("UPDATE assignments SET state='repair_submitted' WHERE completed_at IS NOT NULL")
 with op.batch_alter_table('notifications') as b:
  b.add_column(sa.Column('ticket_id',sa.String(100)));b.create_foreign_key('fk_notifications_ticket','tickets',['ticket_id'],['id'])
 def idcols():return [sa.Column('id',sa.String(100),primary_key=True),sa.Column('created_at',sa.String(40),nullable=False),sa.Column('property_id',sa.String(100),sa.ForeignKey('properties.id'),nullable=False)]
 op.create_table('worker_invitations',*idcols(),sa.Column('technician_id',sa.String(100),sa.ForeignKey('technicians.id'),nullable=False),sa.Column('full_name',sa.String(100),nullable=False),sa.Column('contact_kind',sa.String(10),nullable=False),sa.Column('contact',sa.String(200),nullable=False),sa.Column('employment_expires_at',sa.String(40)),sa.Column('expires_at',sa.String(40),nullable=False),sa.Column('token_hash',sa.String(64),unique=True,nullable=False),sa.Column('pairing_hash',sa.String(64),unique=True,nullable=False),sa.Column('state',sa.String(30),nullable=False),sa.Column('created_by',sa.String(100),sa.ForeignKey('users.id'),nullable=False),sa.Column('redeemed_by',sa.String(100),sa.ForeignKey('users.id')),sa.Column('redeemed_at',sa.String(40)),sa.Column('revoked_at',sa.String(40)))
 with op.batch_alter_table('contact_challenges') as b:
  b.add_column(sa.Column('worker_invitation_id',sa.String(100)));b.create_foreign_key('fk_challenges_worker_invitation','worker_invitations',['worker_invitation_id'],['id'])
 op.create_table('worker_updates',*idcols(),sa.Column('assignment_id',sa.String(100),sa.ForeignKey('assignments.id'),nullable=False),sa.Column('ticket_id',sa.String(100),sa.ForeignKey('tickets.id'),nullable=False),sa.Column('technician_id',sa.String(100),sa.ForeignKey('technicians.id'),nullable=False),sa.Column('actor_id',sa.String(100),sa.ForeignKey('users.id'),nullable=False),sa.Column('kind',sa.String(40),nullable=False),sa.Column('note',sa.Text(),nullable=False),sa.Column('evidence_ids',sa.JSON(),nullable=False),sa.Column('details',sa.JSON(),nullable=False),sa.Column('submission_key',sa.String(160),unique=True),sa.Column('payload_fingerprint',sa.String(64)))
 op.create_table('support_requests',*idcols(),sa.Column('submission_key',sa.String(160),unique=True),sa.Column('payload_fingerprint',sa.String(64)),sa.Column('assignment_id',sa.String(100),sa.ForeignKey('assignments.id'),nullable=False),sa.Column('ticket_id',sa.String(100),sa.ForeignKey('tickets.id'),nullable=False),sa.Column('technician_id',sa.String(100),sa.ForeignKey('technicians.id'),nullable=False),sa.Column('requested_by',sa.String(100),sa.ForeignKey('users.id'),nullable=False),sa.Column('kind',sa.String(30),nullable=False),sa.Column('items',sa.JSON(),nullable=False),sa.Column('reason',sa.Text(),nullable=False),sa.Column('urgency',sa.String(20),nullable=False),sa.Column('evidence_id',sa.String(100),sa.ForeignKey('evidence.id')),sa.Column('destination_checkpoint_id',sa.String(100),sa.ForeignKey('checkpoints.id')),sa.Column('status',sa.String(30),nullable=False),sa.Column('manager_note',sa.Text()),sa.Column('decided_by',sa.String(100),sa.ForeignKey('users.id')),sa.Column('updated_at',sa.String(40),nullable=False),sa.Column('revision',sa.Integer(),nullable=False,server_default='1'))
 op.create_table('reinspection_requests',*idcols(),sa.Column('ticket_id',sa.String(100),sa.ForeignKey('tickets.id'),nullable=False),sa.Column('assignment_id',sa.String(100),sa.ForeignKey('assignments.id'),nullable=False),sa.Column('repair_update_id',sa.String(100),sa.ForeignKey('worker_updates.id'),nullable=False,unique=True),sa.Column('method',sa.String(20),nullable=False),sa.Column('eligibility_reasons',sa.JSON(),nullable=False),sa.Column('status',sa.String(30),nullable=False),sa.Column('reviewed_by',sa.String(100),sa.ForeignKey('users.id')),sa.Column('reviewed_at',sa.String(40)))
 for table in ['worker_invitations','worker_updates','support_requests','reinspection_requests']:op.create_index('ix_'+table+'_property_id',table,['property_id'])
 for table in ['worker_updates','support_requests','reinspection_requests']:op.create_index('ix_'+table+'_ticket_id',table,['ticket_id'])
 for table in ['worker_updates','support_requests']:op.create_index('ix_'+table+'_assignment_id',table,['assignment_id'])

def downgrade():raise RuntimeError('Restore the consistent pre-worker backup; worker access, evidence and audit history must not be discarded.')
