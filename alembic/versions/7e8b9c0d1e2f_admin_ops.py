"""admin ops tables (commands/approvals/usage)

Revision ID: 7e8b9c0d1e2f
Revises: 6d7a1b2c3d4e
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '7e8b9c0d1e2f'
down_revision: Union[str, None] = '6d7a1b2c3d4e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "admin_commands",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("command_type", sa.String(100), nullable=False),
        sa.Column("target_json", sa.Text(), server_default="{}"),
        sa.Column("payload_json", sa.Text(), server_default="{}"),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column("reason_code", sa.String(50), server_default=""),
        sa.Column("case_id", sa.String(100), server_default=""),
        sa.Column("expected_version", sa.Integer(), server_default="0"),
        sa.Column("idempotency_key", sa.String(200), nullable=False),
        sa.Column("requester_id", sa.Integer(), sa.ForeignKey("admin_principals.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(30), server_default="pending"),
        sa.Column("result_json", sa.Text(), server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_admin_commands_key", "admin_commands", ["idempotency_key"])
    op.create_table(
        "approval_decisions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("command_id", sa.Integer(), sa.ForeignKey("admin_commands.id", ondelete="CASCADE"), nullable=False),
        sa.Column("approver_id", sa.Integer(), sa.ForeignKey("admin_principals.id", ondelete="SET NULL"), nullable=True),
        sa.Column("decision", sa.String(20), nullable=False),
        sa.Column("reason", sa.Text(), server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_table(
        "usage_operations",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("meter", sa.String(100), nullable=False),
        sa.Column("operation_key", sa.String(200), nullable=False),
        sa.Column("status", sa.String(30), server_default="reserved"),
        sa.Column("units", sa.Integer(), server_default="1"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_usage_operations_key", "usage_operations", ["operation_key"], unique=True)
    op.create_table(
        "usage_ledger_entries",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("operation_id", sa.Integer(), sa.ForeignKey("usage_operations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("meter", sa.String(100), nullable=False),
        sa.Column("delta", sa.Integer(), nullable=False),
        sa.Column("entry_type", sa.String(30), nullable=False),
        sa.Column("reason", sa.String(100), server_default=""),
        sa.Column("actor", sa.String(100), server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("usage_ledger_entries")
    op.drop_index("ix_usage_operations_key", table_name="usage_operations")
    op.drop_table("usage_operations")
    op.drop_table("approval_decisions")
    op.drop_index("ix_admin_commands_key", table_name="admin_commands")
    op.drop_table("admin_commands")
