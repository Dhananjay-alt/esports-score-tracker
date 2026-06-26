"""add reopened match status

Revision ID: f8eb6a2b510a
Revises: 8169f2a513ae
Create Date: 2026-06-23 06:11:27.520364

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f8eb6a2b510a'
down_revision: Union[str, None] = '8169f2a513ae'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ALTER TYPE ... ADD VALUE must run outside a transaction on older PG; the
    # autocommit block makes this portable.
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE match_status ADD VALUE IF NOT EXISTS 'reopened'")


def downgrade() -> None:
    # Removing an enum value requires recreating the type; not supported here.
    pass
