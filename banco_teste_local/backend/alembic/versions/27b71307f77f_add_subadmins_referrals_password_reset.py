"""add sub_admins, account referral, password_reset_tokens

Revision ID: 27b71307f77f
Revises: 31c750580580
Create Date: 2026-07-19 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '27b71307f77f'
down_revision: Union[str, None] = '31c750580580'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'sub_admins',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('username', sa.String(length=50), nullable=False),
        sa.Column('hashed_password', sa.String(length=255), nullable=False),
        sa.Column('name', sa.String(length=120), nullable=False),
        sa.Column('referral_code', sa.String(length=32), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(), nullable=True),
    )
    op.create_index('ix_sub_admins_username', 'sub_admins', ['username'], unique=True)
    op.create_index('ix_sub_admins_referral_code', 'sub_admins', ['referral_code'], unique=True)

    with op.batch_alter_table('accounts') as batch_op:
        batch_op.add_column(sa.Column('referred_by_sub_admin_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            'fk_accounts_referred_by_sub_admin_id', 'sub_admins', ['referred_by_sub_admin_id'], ['id']
        )
        batch_op.create_index('ix_accounts_referred_by_sub_admin_id', ['referred_by_sub_admin_id'])

    op.create_table(
        'password_reset_tokens',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('token_hash', sa.String(length=64), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('used_at', sa.DateTime(), nullable=True),
        sa.Column('issued_by', sa.String(length=80), nullable=False),
    )
    op.create_index('ix_password_reset_tokens_user_id', 'password_reset_tokens', ['user_id'])
    op.create_index('ix_password_reset_tokens_token_hash', 'password_reset_tokens', ['token_hash'], unique=True)


def downgrade() -> None:
    op.drop_index('ix_password_reset_tokens_token_hash', table_name='password_reset_tokens')
    op.drop_index('ix_password_reset_tokens_user_id', table_name='password_reset_tokens')
    op.drop_table('password_reset_tokens')

    with op.batch_alter_table('accounts') as batch_op:
        batch_op.drop_index('ix_accounts_referred_by_sub_admin_id')
        batch_op.drop_constraint('fk_accounts_referred_by_sub_admin_id', type_='foreignkey')
        batch_op.drop_column('referred_by_sub_admin_id')

    op.drop_index('ix_sub_admins_referral_code', table_name='sub_admins')
    op.drop_index('ix_sub_admins_username', table_name='sub_admins')
    op.drop_table('sub_admins')
