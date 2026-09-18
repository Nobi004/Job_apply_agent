"""admin cases tables

Revision ID: 8f9a0b1c2d3e
Revises: 7e8b9c0d1e2f
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '8f9a0b1c2d3e'
down_revision: Union[str, None] = '7e8b9c0d1e2f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("admin_principals", sa.Column("totp_secret", sa.String(64), server_default=""))
    op.add_column("admin_principals", sa.Column("totp_enabled", sa.Boolean(), server_default="0"))
    op.add_column("admin_sessions", sa.Column("step_up_at", sa.DateTime(), nullable=True))
    op.create_table(
        "export_jobs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("report", sa.String(50), nullable=False),
        sa.Column("format", sa.String(10), server_default="csv"),
        sa.Column("status", sa.String(20), server_default="completed"),
        sa.Column("row_count", sa.Integer(), server_default="0"),
        sa.Column("checksum", sa.String(64), server_default=""),
        sa.Column("content", sa.Text(), server_default=""),
        sa.Column("requester_id", sa.Integer(), sa.ForeignKey("admin_principals.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("expires_at", sa.DateTime(), nullable=True),
    )
    op.create_table(
        "pause_states",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("scope", sa.String(100), nullable=False),
        sa.Column("paused", sa.Integer(), server_default="0"),
        sa.Column("reason", sa.Text(), server_default=""),
        sa.Column("actor", sa.String(100), server_default=""),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_pause_scope", "pause_states", ["scope"], unique=True)
    op.create_table(
        "support_cases",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(50), server_default="general"),
        sa.Column("severity", sa.String(20), server_default="normal"),
        sa.Column("status", sa.String(20), server_default="open"),
        sa.Column("assignee_id", sa.Integer(), sa.ForeignKey("admin_principals.id", ondelete="SET NULL"), nullable=True),
        sa.Column("summary", sa.Text(), server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_table(
        "case_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("case_id", sa.Integer(), sa.ForeignKey("support_cases.id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor_id", sa.Integer(), nullable=True),
        sa.Column("kind", sa.String(30), server_default="note"),
        sa.Column("body", sa.Text(), server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("case_events")
    op.drop_table("support_cases")
    op.drop_index("ix_pause_scope", table_name="pause_states")
    op.drop_table("pause_states")
    op.drop_table("export_jobs")
    op.drop_column("admin_sessions", "step_up_at")
    op.drop_column("admin_principals", "totp_enabled")
    op.drop_column("admin_principals", "totp_secret")
