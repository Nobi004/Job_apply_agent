"""Alembic environment configuration.

Hardened for production:
- Uses DATABASE_URL from environment
- Imports all models for schema detection
- Supports both offline and online migrations
"""
import os
import sys
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool
from alembic import context

# Ensure project root is in path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from src.models.base import Base
from src.models.event import DomainEvent  # ensure domain_events in Base.metadata

# Import ALL models so Alembic can detect them for autogenerate
from src.models.user import User, Subscription, AuditLog
from src.models.job import Company, Job, JobRequirement
from src.models.application import Application, ApplicationEvent, ApplicationDocument
from src.models.networking import Contact, OutreachMessage, Interview, FollowUpSchedule
from src.models.policy import AgentPolicy
from src.models.outcome import Outcome
from src.models.feedback import MatchFeedback
from src.models.notification import NotificationPreference
from src.models.candidate import (
    CandidateProfile,
    CandidateSkill,
    CandidateExperience,
    ExperienceAchievement,
    CandidateProject,
    CandidateEducation,
    CareerPreference,
)
from src.models.usage import UserUsage, OutreachTemplate, MarketSnapshot, SavedSearch
from src.models.search_preferences import SearchPreferences
from src.models.search_run import SearchRun
from src.models.user_job_state import UserJobState
from src.models.user_telegram import UserTelegramConfig

config = context.config

# Override sqlalchemy.url from environment if available
database_url = os.getenv("DATABASE_URL")
if database_url:
    config.set_main_option("sqlalchemy.url", database_url)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline():
    """Run migrations in 'offline' mode.

    Configures the context with just a URL and not an Engine.
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    """Run migrations in 'online' mode.

    Creates an Engine and associates a connection with the context.
    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
