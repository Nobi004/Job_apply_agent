"""quality finding document link (quarantine enforcement)

Revision ID: d1e2f3a4b5c6
Revises: 2b3c4d5e6f7a
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd1e2f3a4b5c6'
down_revision: Union[str, None] = '2b3c4d5e6f7a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("quality_findings") as batch:
        batch.add_column(sa.Column("application_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("doc_type", sa.String(50), nullable=True))
        batch.add_column(sa.Column("file_path", sa.Text(), nullable=True))
        batch.create_index("ix_quality_finding_app", ["application_id"])


def downgrade() -> None:
    with op.batch_alter_table("quality_findings") as batch:
        batch.drop_index("ix_quality_finding_app")
        batch.drop_column("file_path")
        batch.drop_column("doc_type")
        batch.drop_column("application_id")
