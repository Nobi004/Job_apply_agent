"""admin command idempotency uniqueness

Revision ID: 1b2c3d4e5f6a
Revises: 0a1b2c3d4e5f
"""
from typing import Sequence, Union

from alembic import op


revision: str = '1b2c3d4e5f6a'
down_revision: Union[str, None] = '0a1b2c3d4e5f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "ix_admin_commands_requester_key",
        "admin_commands",
        ["requester_id", "idempotency_key"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_admin_commands_requester_key", table_name="admin_commands")
