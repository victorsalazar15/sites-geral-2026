"""add admin_adjustment transaction type

Revision ID: 2b4af2e19855
Revises: d179b53b74a3
Create Date: 2026-07-16 17:57:39.155067

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '2b4af2e19855'
down_revision: Union[str, None] = 'd179b53b74a3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('transactions') as batch_op:
        batch_op.alter_column(
            'type',
            existing_type=sa.VARCHAR(length=8),
            type_=sa.Enum('DEPOSIT', 'TRANSFER', 'ADMIN_ADJUSTMENT', name='transactiontype'),
            existing_nullable=False,
        )


def downgrade() -> None:
    with op.batch_alter_table('transactions') as batch_op:
        batch_op.alter_column(
            'type',
            existing_type=sa.Enum('DEPOSIT', 'TRANSFER', 'ADMIN_ADJUSTMENT', name='transactiontype'),
            type_=sa.VARCHAR(length=8),
            existing_nullable=False,
        )
