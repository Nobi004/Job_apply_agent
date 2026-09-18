"""admin idle + recovery columns/tables

Revision ID: 9a0b1c2d3e4f
Revises: 8f9a0b1c2d3e
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '9a0b1c2d3e4f'
down_revision: Union[str, None] = '8f9a0b1c2d3e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # totp_secret/totp_enabled/step_up_at landed in 8f9a0b1c2d3e; only add idle + recovery here.
    op.add_column("admin_sessions", sa.Column("last_seen_at", sa.DateTime(), nullable=True))
    op.create_table(
        "admin_recovery_codes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("principal_id", sa.Integer(), sa.ForeignKey("admin_principals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("code_hash", sa.String(128), nullable=False),
        sa.Column("used_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("admin_recovery_codes")
    op.drop_column("admin_sessions", "last_seen_at")
    # step_up_at/totp_* were added in 8f9a0b1c2d3e for fresh DBs; keep downgrade additive-safe
