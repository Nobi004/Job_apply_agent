"""Notification Preference model — persistent storage for user notification settings."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, Text

from .base import Base


class NotificationPreference(Base):
    """User notification preferences, persisted to database."""

    __tablename__ = "notification_preferences"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True, unique=True)

    email_enabled = Column(Boolean, default=False)
    email_address = Column(Text, default="")
    digest_frequency = Column(Text, default="daily")  # realtime, daily, weekly, none

    webhook_enabled = Column(Boolean, default=False)
    webhook_url = Column(Text, default="")
    webhook_type = Column(Text, default="custom")  # slack, discord, custom

    notify_new_jobs = Column(Boolean, default=True)
    notify_applications = Column(Boolean, default=True)
    notify_followups = Column(Boolean, default=True)
    notify_errors = Column(Boolean, default=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc)
    )
