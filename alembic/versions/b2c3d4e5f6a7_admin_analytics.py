"""admin analytics tables

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f7
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b2c3d4e5f6a7'
down_revision: Union[str, None] = 'a1b2c3d4e5f7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "aggregate_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("metric_id", sa.String(100), nullable=False),
        sa.Column("metric_version", sa.String(20), server_default="v1"),
        sa.Column("period", sa.String(30), server_default="30d"),
        sa.Column("numerator", sa.Integer(), server_default="0"),
        sa.Column("denominator", sa.Integer(), server_default="0"),
        sa.Column("coverage", sa.Integer(), server_default="0"),
        sa.Column("computed_at", sa.DateTime(), nullable=True),
    )
    op.create_table(
        "report_schedules",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("report", sa.String(50), nullable=False),
        sa.Column("cadence", sa.String(20), server_default="weekly"),
        sa.Column("owner_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(20), server_default="active"),
        sa.Column("last_run_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_table(
        "flag_versions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("flag", sa.String(100), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1"),
        sa.Column("value_json", sa.Text(), server_default="{}"),
        sa.Column("owner", sa.String(100), server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("flag_versions")
    op.drop_table("report_schedules")
    op.drop_table("aggregate_snapshots")
