"""Add optional account usernames while preserving contact-based sign-in."""
from alembic import op
import sqlalchemy as sa

revision='c126d1900006'
down_revision='c126d1900005'
branch_labels=None
depends_on=None

def upgrade():
 with op.batch_alter_table('users') as b:
  b.add_column(sa.Column('username',sa.String(80),nullable=True))
  b.create_unique_constraint('uq_users_username',['username'])

def downgrade():
 with op.batch_alter_table('users') as b:
  b.drop_constraint('uq_users_username',type_='unique')
  b.drop_column('username')
