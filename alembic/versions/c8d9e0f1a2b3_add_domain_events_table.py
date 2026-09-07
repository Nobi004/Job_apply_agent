"""add domain_events table

Revision ID: c8d9e0f1a2b3
Revises: b7c8d9e0f123
Create Date: 2026-09-07
"""
from alembic import op
import sqlalchemy as sa

revision = "c8d9e0f1a2b3"
down_revision = "b7c8d9e0f123"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "domain_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("event_name", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), server_default=""),
        sa.Column("data", sa.Text(), server_default="{}"),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_domain_events_event_name"),
        "domain_events",
        ["event_name"],
    )
    op.create_index(
        op.f("ix_domain_events_user_id"),
        "domain_events",
        ["user_id"],
    )
    op.create_index(
        op.f("ix_domain_events_created_at"),
        "domain_events",
        ["created_at"],
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_domain_events_created_at"))
    op.drop_index(op.f("ix_domain_events_user_id"))
    op.drop_index(op.f("ix_domain_events_event_name"))
    op.drop_table("domain_events")
