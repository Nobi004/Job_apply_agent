"""admin tail tables (outbox/quality/cohorts)

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c3d4e5f6a7b8'
down_revision: Union[str, None] = 'b2c3d4e5f6a7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "outbox_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("event_id", sa.String(200), nullable=False),
        sa.Column("event_name", sa.String(200), nullable=False),
        sa.Column("schema_version", sa.Integer(), server_default="1"),
        sa.Column("payload_json", sa.Text(), server_default="{}"),
        sa.Column("status", sa.String(20), server_default="pending"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_outbox_event_id", "outbox_events", ["event_id"], unique=True)
    op.create_table(
        "quality_findings",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("dimension", sa.String(100), server_default=""),
        sa.Column("severity", sa.String(20), server_default="normal"),
        sa.Column("detail", sa.Text(), server_default=""),
        sa.Column("status", sa.String(20), server_default="open"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_table(
        "model_releases",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("route", sa.String(100), nullable=False),
        sa.Column("version", sa.String(50), nullable=False),
        sa.Column("status", sa.String(20), server_default="draft"),
        sa.Column("evaluation", sa.Text(), server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_table(
        "cohort_segments",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("rule_json", sa.Text(), server_default="{}"),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("cohort_segments")
    op.drop_table("model_releases")
    op.drop_table("quality_findings")
    op.drop_index("ix_outbox_event_id", table_name="outbox_events")
    op.drop_table("outbox_events")
