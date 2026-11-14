"""add external_recipient_name to transactions

Revision ID: 31c750580580
Revises: d31c9509d65e
Create Date: 2026-07-17 23:05:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '31c750580580'
down_revision: Union[str, None] = 'd31c9509d65e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('transactions') as batch_op:
        batch_op.add_column(sa.Column('external_recipient_name', sa.String(length=120), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('transactions') as batch_op:
        batch_op.drop_column('external_recipient_name')
