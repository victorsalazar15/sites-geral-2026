"""allow external pix transfers (nullable to_account_id + external_key)

Revision ID: d31c9509d65e
Revises: 2b4af2e19855
Create Date: 2026-07-17 21:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd31c9509d65e'
down_revision: Union[str, None] = '2b4af2e19855'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('transactions') as batch_op:
        batch_op.alter_column(
            'to_account_id',
            existing_type=sa.Integer(),
            nullable=True,
        )
        batch_op.add_column(sa.Column('external_key', sa.String(length=140), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('transactions') as batch_op:
        batch_op.drop_column('external_key')
        batch_op.alter_column(
            'to_account_id',
            existing_type=sa.Integer(),
            nullable=False,
        )
