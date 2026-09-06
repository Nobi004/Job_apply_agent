"""add last_run_at and next_run_at to search_preferences

Revision ID: 215b7803bb1c
Revises: 53004b20912e
Create Date: 2026-09-05 17:05:40.257611
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '215b7803bb1c'
down_revision: Union[str, None] = '53004b20912e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('search_preferences', sa.Column('last_run_at', sa.DateTime(), nullable=True))
    op.add_column('search_preferences', sa.Column('next_run_at', sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column('search_preferences', 'next_run_at')
    op.drop_column('search_preferences', 'last_run_at')
