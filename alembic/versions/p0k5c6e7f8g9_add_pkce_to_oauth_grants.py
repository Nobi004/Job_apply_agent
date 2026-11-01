"""Add PKCE challenge columns to oauth_grants

Authorization-code grants now persist the S256 code_challenge so the token
endpoint can verify the RFC 7636 code_verifier. Nullable: only authorization-
code rows carry a challenge; access/refresh rows leave these NULL.

Revision ID: p0k5c6e7f8g9
Revises: z9y8x7w6v5u4
Create Date: 2026-11-01 06:10:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'p0k5c6e7f8g9'
down_revision: Union[str, None] = 'z9y8x7w6v5u4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('oauth_grants', sa.Column('code_challenge', sa.Text(), nullable=True))
    op.add_column('oauth_grants', sa.Column('code_challenge_method', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('oauth_grants', 'code_challenge_method')
    op.drop_column('oauth_grants', 'code_challenge')
