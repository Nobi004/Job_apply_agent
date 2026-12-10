"""Add oauth_clients and oauth_grants tables for AI connector auth

Revision ID: z1y2x3w4v5u6
Revises: f3a4b5c6d7e8
Create Date: 2026-10-13 15:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'z1y2x3w4v5u6'
down_revision: Union[str, None] = 'f3a4b5c6d7e8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'oauth_clients',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('redirect_uri', sa.Text(), nullable=False),
        sa.Column('scopes', sa.Text(), nullable=False, server_default=''),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_oauth_clients_name', 'oauth_clients', ['name'], unique=True)

    op.create_table(
        'oauth_grants',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('client_id', sa.Integer(), nullable=False),
        sa.Column('token_hash', sa.Text(), nullable=False),
        sa.Column('scopes', sa.Text(), nullable=False, server_default=''),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('revoked_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['client_id'], ['oauth_clients.id']),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_oauth_grants_user_id', 'oauth_grants', ['user_id'], unique=False)
    op.create_index('ix_oauth_grants_client_id', 'oauth_grants', ['client_id'], unique=False)
    op.create_index('ix_oauth_grants_token_hash', 'oauth_grants', ['token_hash'], unique=True)

    # Seed default connector clients
    op.execute(
        "INSERT INTO oauth_clients (name, redirect_uri, scopes, is_active, created_at) "
        "VALUES ('chatgpt', 'https://chatgpt.com/a/gpt-actions/oauth/callback', "
        "'jobs:read,jobs:write,ats:scan,applications:read,applications:write,documents:generate,digest:read,digest:write,outreach:write', TRUE, CURRENT_TIMESTAMP)"
    )
    op.execute(
        "INSERT INTO oauth_clients (name, redirect_uri, scopes, is_active, created_at) "
        "VALUES ('claude', 'https://claude.ai/api/mcp/auth/callback', "
        "'jobs:read,jobs:write,ats:scan,applications:read,applications:write,documents:generate,digest:read,digest:write,outreach:write', TRUE, CURRENT_TIMESTAMP)"
    )


def downgrade() -> None:
    op.drop_index('ix_oauth_grants_token_hash', table_name='oauth_grants')
    op.drop_index('ix_oauth_grants_client_id', table_name='oauth_grants')
    op.drop_index('ix_oauth_grants_user_id', table_name='oauth_grants')
    op.drop_table('oauth_grants')

    op.drop_index('ix_oauth_clients_name', table_name='oauth_clients')
    op.drop_table('oauth_clients')
