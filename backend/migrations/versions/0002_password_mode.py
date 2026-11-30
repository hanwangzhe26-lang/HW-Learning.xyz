"""Preserve existing trimmed-password compatibility; new passwords are exact."""
from alembic import op
import sqlalchemy as sa
revision='0002'
down_revision='0001'
def upgrade():
    op.add_column('users',sa.Column('password_mode',sa.String(16),nullable=False,server_default='legacy_trim'))
    op.create_check_constraint('ck_users_password_mode','users',"password_mode IN ('legacy_trim','exact')")
def downgrade():
    op.drop_constraint('ck_users_password_mode','users',type_='check')
    op.drop_column('users','password_mode')
