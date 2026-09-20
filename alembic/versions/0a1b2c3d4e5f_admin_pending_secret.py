"""admin pending MFA secret

Revision ID: 0a1b2c3d4e5f
Revises: f6a7b8c9d0e1
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0a1b2c3d4e5f'
down_revision: Union[str, None] = 'f6a7b8c9d0e1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("admin_principals", sa.Column("pending_totp_secret", sa.String(64), server_default=""))


def downgrade() -> None:
    op.drop_column("admin_principals", "pending_totp_secret")
