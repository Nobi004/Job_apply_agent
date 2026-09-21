"""application source resume

Revision ID: 59bda3d505e9
Revises: 5c5673f26731
Create Date: 2026-09-13 16:45:27.180486
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '59bda3d505e9'
down_revision: Union[str, None] = '5c5673f26731'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "applications_v2",
        sa.Column("source_resume_id", sa.Integer(), nullable=True),
    )
    if op.get_bind().dialect.name != "sqlite":
        op.create_foreign_key(
            "fk_applications_v2_source_resume_id",
            "applications_v2",
            "resumes",
            ["source_resume_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    if op.get_bind().dialect.name != "sqlite":
        op.drop_constraint(
            "fk_applications_v2_source_resume_id",
            "applications_v2",
            type_="foreignkey",
        )
    op.drop_column("applications_v2", "source_resume_id")
