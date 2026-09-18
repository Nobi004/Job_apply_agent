"""admin staff principals + sessions

Revision ID: 6d7a1b2c3d4e
Revises: e4a8157b381f (auth sessions head; the previously referenced
59bda3d505e9 was never created, so the chain is rebased onto the true
prior head without rewriting any applied history)
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '6d7a1b2c3d4e'
down_revision: Union[str, None] = 'e4a8157b381f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "admin_principals",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("display_name", sa.String(255), server_default=""),
        sa.Column("is_active", sa.Boolean(), server_default="1"),
        sa.Column("roles", sa.Text(), server_default="owner"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_admin_principals_email", "admin_principals", ["email"], unique=True)
    op.create_table(
        "admin_sessions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("principal_id", sa.Integer(), sa.ForeignKey("admin_principals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(128), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.Column("ip_address", sa.String(64), server_default=""),
    )
    op.create_index("ix_admin_sessions_principal", "admin_sessions", ["principal_id"])
    op.create_index("ix_admin_sessions_token", "admin_sessions", ["token_hash"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_admin_sessions_token", table_name="admin_sessions")
    op.drop_index("ix_admin_sessions_principal", table_name="admin_sessions")
    op.drop_table("admin_sessions")
    op.drop_index("ix_admin_principals_email", table_name="admin_principals")
    op.drop_table("admin_principals")
