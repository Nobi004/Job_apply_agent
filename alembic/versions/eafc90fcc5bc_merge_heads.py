"""merge heads

Revision ID: eafc90fcc5bc
Revises: 001_initial, 005
Create Date: 2026-09-05 16:32:45.284175
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'eafc90fcc5bc'
down_revision: Union[str, None] = ('001_initial', '005')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
