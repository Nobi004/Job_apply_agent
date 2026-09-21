"""admin privacy + incidents tables

Revision ID: a1b2c3d4e5f7
Revises: 9a0b1c2d3e4f
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1b2c3d4e5f7'
down_revision: Union[str, None] = '9a0b1c2d3e4f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # admin_recovery_codes is created by 9a0b1c2d3e4f; create here only if
    # a database skipped that revision (defensive, both unreleased).
    conn = op.get_bind()
    if not sa.inspect(conn).has_table("admin_recovery_codes"):
        op.create_table(
            "admin_recovery_codes",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("principal_id", sa.Integer(), sa.ForeignKey("admin_principals.id", ondelete="CASCADE"), nullable=False),
            sa.Column("code_hash", sa.String(128), nullable=False),
            sa.Column("used_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )
    op.create_table(
        "data_requests",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(30), server_default="deletion"),
        sa.Column("status", sa.String(30), server_default="completed"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_table(
        "deletion_tombstones",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("email_hash", sa.String(64), server_default=""),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_tombstone_user", "deletion_tombstones", ["user_id"], unique=True)
    op.create_table(
        "incidents",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("title", sa.Text(), server_default=""),
        sa.Column("severity", sa.String(20), server_default="normal"),
        sa.Column("status", sa.String(20), server_default="open"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_table(
        "incident_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("incident_id", sa.Integer(), sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor_id", sa.Integer(), nullable=True),
        sa.Column("body", sa.Text(), server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("incident_events")
    op.drop_table("incidents")
    op.drop_index("ix_tombstone_user", table_name="deletion_tombstones")
    op.drop_table("deletion_tombstones")
    op.drop_table("data_requests")
    op.drop_table("admin_recovery_codes")
