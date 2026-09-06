"""add search preferences, search runs, user job state, user telegram, and job history columns

Revision ID: 53004b20912e
Revises: eafc90fcc5bc
Create Date: 2026-09-05 16:33:09.693157
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '53004b20912e'
down_revision: Union[str, None] = 'eafc90fcc5bc'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── New tables ────────────────────────────────────────────────────

    op.create_table(
        'search_preferences',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('frequency', sa.Text(), nullable=False, server_default='daily'),
        sa.Column('preferred_hour', sa.Integer(), nullable=False, server_default='9'),
        sa.Column('timezone', sa.Text(), nullable=False, server_default='Asia/Dhaka'),
        sa.Column('keywords', sa.Text(), nullable=True, server_default=''),
        sa.Column('sources', sa.Text(), nullable=True, server_default=''),
        sa.Column('min_match_score', sa.Float(), nullable=False, server_default='70.0'),
        sa.Column('max_results_per_search', sa.Integer(), nullable=False, server_default='10'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_search_preferences_user_id', 'search_preferences', ['user_id'], unique=True)

    op.create_table(
        'search_runs',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('started_at', sa.DateTime(), nullable=False),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.Column('status', sa.Text(), nullable=False, server_default='running'),
        sa.Column('sources_attempted', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('sources_succeeded', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('jobs_discovered', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('jobs_after_dedup', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('jobs_after_history_filter', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('jobs_matched', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('jobs_notified', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('duration_ms', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_search_runs_user_id', 'search_runs', ['user_id'], unique=False)

    op.create_table(
        'user_job_states',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('job_id', sa.Integer(), nullable=False),
        sa.Column('first_seen_at', sa.DateTime(), nullable=False),
        sa.Column('last_seen_at', sa.DateTime(), nullable=False),
        sa.Column('times_seen', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('last_notified_at', sa.DateTime(), nullable=True),
        sa.Column('saved', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('ignored', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('opened', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['job_id'], ['jobs_v2.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_user_job_states_user_id', 'user_job_states', ['user_id'], unique=False)
    op.create_index('ix_user_job_states_job_id', 'user_job_states', ['job_id'], unique=False)

    op.create_table(
        'user_telegram_configs',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('chat_id', sa.Text(), nullable=True),
        sa.Column('connected', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('connected_at', sa.DateTime(), nullable=True),
        sa.Column('notifications_enabled', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('digest_enabled', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_user_telegram_configs_user_id', 'user_telegram_configs', ['user_id'], unique=True)

    # ── New columns on jobs_v2 ────────────────────────────────────────

    op.add_column('jobs_v2', sa.Column('first_seen_at', sa.DateTime(), nullable=True))
    op.add_column('jobs_v2', sa.Column('last_seen_at', sa.DateTime(), nullable=True))
    op.add_column('jobs_v2', sa.Column('times_seen', sa.Integer(), nullable=True, server_default='0'))


def downgrade() -> None:
    # ── Remove new columns from jobs_v2 ───────────────────────────────

    op.drop_column('jobs_v2', 'times_seen')
    op.drop_column('jobs_v2', 'last_seen_at')
    op.drop_column('jobs_v2', 'first_seen_at')

    # ── Drop new tables ───────────────────────────────────────────────

    op.drop_index('ix_user_telegram_configs_user_id', table_name='user_telegram_configs')
    op.drop_table('user_telegram_configs')

    op.drop_index('ix_user_job_states_job_id', table_name='user_job_states')
    op.drop_index('ix_user_job_states_user_id', table_name='user_job_states')
    op.drop_table('user_job_states')

    op.drop_index('ix_search_runs_user_id', table_name='search_runs')
    op.drop_table('search_runs')

    op.drop_index('ix_search_preferences_user_id', table_name='search_preferences')
    op.drop_table('search_preferences')
