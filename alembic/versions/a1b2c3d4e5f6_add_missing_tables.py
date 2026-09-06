"""add missing tables: match_feedback, notification_preferences

Revision ID: a1b2c3d4e5f6
Revises: 215b7803bb1c
Create Date: 2026-09-06 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, None] = '215b7803bb1c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'match_feedback',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('candidate_id', sa.Integer(), nullable=False),
        sa.Column('match_id', sa.Integer(), nullable=False),
        sa.Column('job_id', sa.Integer(), nullable=False),
        sa.Column('application_id', sa.Integer(), nullable=True),
        sa.Column('rating', sa.Integer(), nullable=False),
        sa.Column('recommendation_followed', sa.Integer(), nullable=True),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('missing_signals', sa.Text(), nullable=True),
        sa.Column('preferred_action', sa.String(length=50), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_match_feedback_user_id', 'match_feedback', ['user_id'])
    op.create_index('ix_match_feedback_candidate_id', 'match_feedback', ['candidate_id'])
    op.create_index('ix_match_feedback_match_id', 'match_feedback', ['match_id'])
    op.create_index('ix_match_feedback_job_id', 'match_feedback', ['job_id'])
    op.create_index('ix_match_feedback_application_id', 'match_feedback', ['application_id'])

    op.create_table(
        'notification_preferences',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('email_enabled', sa.Boolean(), nullable=True),
        sa.Column('email_address', sa.Text(), nullable=True),
        sa.Column('digest_frequency', sa.Text(), nullable=True),
        sa.Column('webhook_enabled', sa.Boolean(), nullable=True),
        sa.Column('webhook_url', sa.Text(), nullable=True),
        sa.Column('webhook_type', sa.Text(), nullable=True),
        sa.Column('notify_new_jobs', sa.Boolean(), nullable=True),
        sa.Column('notify_applications', sa.Boolean(), nullable=True),
        sa.Column('notify_followups', sa.Boolean(), nullable=True),
        sa.Column('notify_errors', sa.Boolean(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id')
    )
    op.create_index('ix_notification_preferences_user_id', 'notification_preferences', ['user_id'])


def downgrade() -> None:
    op.drop_index('ix_notification_preferences_user_id', table_name='notification_preferences')
    op.drop_table('notification_preferences')
    op.drop_index('ix_match_feedback_application_id', table_name='match_feedback')
    op.drop_index('ix_match_feedback_job_id', table_name='match_feedback')
    op.drop_index('ix_match_feedback_match_id', table_name='match_feedback')
    op.drop_index('ix_match_feedback_candidate_id', table_name='match_feedback')
    op.drop_index('ix_match_feedback_user_id', table_name='match_feedback')
    op.drop_table('match_feedback')
