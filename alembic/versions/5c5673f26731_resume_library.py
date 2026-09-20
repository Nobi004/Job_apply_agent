"""resume library

Revision ID: 5c5673f26731
Revises: e4a8157b381f
Create Date: 2026-09-13 05:44:41.832373
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '5c5673f26731'
down_revision: Union[str, None] = 'e4a8157b381f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "resumes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("label", sa.Text()),
        sa.Column("role_tag", sa.Text()),
        sa.Column("original_filename", sa.Text()),
        sa.Column("mime", sa.String(100)),
        sa.Column("storage_path", sa.Text(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("parsed_json", sa.JSON(), nullable=True),
        sa.Column("parse_source", sa.String(10), server_default="pending"),
        sa.Column("ats_last_score", sa.Float(), nullable=True),
        sa.Column("ats_checked_at", sa.DateTime(), nullable=True),
        sa.Column("is_primary", sa.Boolean(), server_default="0"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("ix_resumes_user_id", "resumes", ["user_id"])
    op.create_index("ix_resumes_sha256", "resumes", ["sha256"])
    op.add_column(
        "application_documents",
        sa.Column("source_resume_id", sa.Integer(), nullable=True),
    )
    # Plain ADD CONSTRAINT needs no table reflection, so it cannot trip
    # over dangling FKs older migrations left behind. SQLite neither
    # enforces FKs nor runs migrations in production (schemas come from
    # create_all), so the constraint is PG-only by design.
    if op.get_bind().dialect.name != "sqlite":
        op.create_foreign_key(
            "fk_application_documents_source_resume_id",
            "application_documents",
            "resumes",
            ["source_resume_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    if op.get_bind().dialect.name != "sqlite":
        op.drop_constraint(
            "fk_application_documents_source_resume_id",
            "application_documents",
            type_="foreignkey",
        )
    op.drop_column("application_documents", "source_resume_id")
    op.drop_index("ix_resumes_sha256", table_name="resumes")
    op.drop_index("ix_resumes_user_id", table_name="resumes")
    op.drop_table("resumes")
