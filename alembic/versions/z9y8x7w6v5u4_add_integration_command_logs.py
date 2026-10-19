"""Add integration_command_logs table for AI connector command audit trail

Revision ID: z9y8x7w6v5u4_add_integration_command_logs
Revises: z1y2x3w4v5u6
Create Date: 2026-10-13 16:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'z9y8x7w6v5u4'
down_revision: Union[str, None] = 'z1y2x3w4v5u6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'integration_command_logs',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('client', sa.Text(), nullable=False),
        sa.Column('tool_name', sa.Text(), nullable=False),
        sa.Column('arguments', sa.Text(), nullable=True),
        sa.Column('result_summary', sa.Text(), nullable=True),
        sa.Column('status', sa.Text(), nullable=False),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('duration_ms', sa.Integer(), nullable=True),
        sa.Column('ip_address', sa.String(45), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_integration_command_logs_user_id', 'integration_command_logs', ['user_id'], unique=False)
    op.create_index('ix_integration_command_logs_client', 'integration_command_logs', ['client'], unique=False)
    op.create_index('ix_integration_command_logs_tool_name', 'integration_command_logs', ['tool_name'], unique=False)
    op.create_index('ix_integration_command_logs_status', 'integration_command_logs', ['status'], unique=False)
    op.create_index('ix_integration_command_logs_created_at', 'integration_command_logs', ['created_at'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_integration_command_logs_created_at', table_name='integration_command_logs')
    op.drop_index('ix_integration_command_logs_status', table_name='integration_command_logs')
    op.drop_index('ix_integration_command_logs_tool_name', table_name='integration_command_logs')
    op.drop_index('ix_integration_command_logs_client', table_name='integration_command_logs')
    op.drop_index('ix_integration_command_logs_user_id', table_name='integration_command_logs')
    op.drop_table('integration_command_logs')
