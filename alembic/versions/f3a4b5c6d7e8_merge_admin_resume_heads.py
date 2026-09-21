"""merge admin and resume migration heads

Revision ID: f3a4b5c6d7e8
Revises: d1e2f3a4b5c6, 59bda3d505e9
Reconciles the admin repair chain (through the quality-finding document
link) with the resume-library chain (resumes table + source_resume_id).
Both lines' DDL is already in history; this merge carries no new schema
operations so fresh databases upgrade through both legs to one head.
"""
from typing import Sequence, Union


revision: str = 'f3a4b5c6d7e8'
down_revision: Union[str, Sequence[str], None] = ('d1e2f3a4b5c6', '59bda3d505e9')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
