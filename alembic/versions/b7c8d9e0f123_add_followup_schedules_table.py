"""add followup_schedules table

Revision ID: b7c8d9e0f123
Revises: a1b2c3d4e5f6
Create Date: 2026-09-06
"""
from alembic import op
import sqlalchemy as sa

revision = "b7c8d9e0f123"
down_revision = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "followup_schedules",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column(
            "contact_id",
            sa.Integer(),
            sa.ForeignKey("contacts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("contact_name", sa.Text(), nullable=False),
        sa.Column("company", sa.Text(), nullable=True),
        sa.Column("job_title", sa.Text(), nullable=True),
        sa.Column("outreach_type", sa.Text(), server_default="follow_up"),
        sa.Column("scheduled_date", sa.DateTime(), nullable=False),
        sa.Column("priority", sa.Text(), server_default="medium"),
        sa.Column("status", sa.Text(), server_default="pending"),
        sa.Column("message_template", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("sent_at", sa.DateTime(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_followup_schedules_contact_id"),
        "followup_schedules",
        ["contact_id"],
    )
    op.create_index(
        op.f("ix_followup_schedules_user_id"),
        "followup_schedules",
        ["user_id"],
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_followup_schedules_user_id"))
    op.drop_index(op.f("ix_followup_schedules_contact_id"))
    op.drop_table("followup_schedules")
