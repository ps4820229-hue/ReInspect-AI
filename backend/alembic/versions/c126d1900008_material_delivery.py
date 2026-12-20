"""Link material support requests to audited delivery plans and receipts."""
from alembic import op
import sqlalchemy as sa
revision='c126d1900008'
down_revision='c126d1900007'
branch_labels=None
depends_on=None
def upgrade():
 op.create_table('deliveries',sa.Column('id',sa.String(100),primary_key=True),sa.Column('created_at',sa.String(40),nullable=False),sa.Column('property_id',sa.String(100),sa.ForeignKey('properties.id'),nullable=False),sa.Column('support_request_id',sa.String(100),sa.ForeignKey('support_requests.id'),nullable=False,unique=True),sa.Column('status',sa.String(40),nullable=False),sa.Column('plan',sa.JSON(),nullable=False),sa.Column('mission_id',sa.String(100),sa.ForeignKey('missions.id'),nullable=True,unique=True),sa.Column('updated_at',sa.String(40),nullable=False),sa.Column('completed_at',sa.String(40)),sa.Column('revision',sa.Integer(),nullable=False,server_default='1'),sa.Column('receipt_hash',sa.String(64)),sa.Column('receipt_expires_at',sa.String(40)),sa.Column('receipt_attempts',sa.Integer(),nullable=False,server_default='0'),sa.Column('receipt',sa.JSON()))
 op.create_index('ix_deliveries_property_id','deliveries',['property_id'])
 op.create_table('delivery_events',sa.Column('id',sa.String(100),primary_key=True),sa.Column('created_at',sa.String(40),nullable=False),sa.Column('property_id',sa.String(100),sa.ForeignKey('properties.id'),nullable=False),sa.Column('delivery_id',sa.String(100),sa.ForeignKey('deliveries.id'),nullable=False),sa.Column('actor_id',sa.String(100),sa.ForeignKey('users.id')),sa.Column('kind',sa.String(80),nullable=False),sa.Column('from_status',sa.String(40)),sa.Column('to_status',sa.String(40),nullable=False),sa.Column('details',sa.JSON(),nullable=False),sa.Column('external_id',sa.String(120),unique=True),sa.Column('payload_hash',sa.String(64)))
 op.create_index('ix_delivery_events_property_id','delivery_events',['property_id']);op.create_index('ix_delivery_events_delivery_id','delivery_events',['delivery_id'])
 # Existing support records remain unchanged. Unknown prior handoffs are on hold,
 # never fabricated as received deliveries. Initial provenance is explicitly legacy.
 op.execute("INSERT INTO deliveries (id,created_at,property_id,support_request_id,status,plan,updated_at,revision,receipt_attempts) SELECT 'DEL-'||id,created_at,property_id,id,CASE WHEN status IN ('REQUESTED','APPROVED','REJECTED','CANCELLED') THEN status ELSE 'ON_HOLD' END,'{}',updated_at,1,0 FROM support_requests WHERE kind='materials'")
 op.execute("INSERT INTO delivery_events (id,created_at,property_id,delivery_id,kind,to_status,details) SELECT 'MIG-'||id,created_at,property_id,id,'legacy_request_linked',status,'{\"source\":\"legacy_migration\",\"note\":\"Linked existing material request; no journey or receipt inferred.\"}' FROM deliveries")
def downgrade():raise RuntimeError('Restore a consistent backup; delivery receipts and event history must not be discarded.')
