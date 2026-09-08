"""User Telegram Config model — per-user Telegram connection settings."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, Text

from .base import Base


class UserTelegramConfig(Base):
    """Per-user Telegram bot connection and notification settings."""

    __tablename__ = "user_telegram_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True, unique=True)

    chat_id = Column(Text, nullable=True)
    connected = Column(Boolean, nullable=False, default=False)
    connected_at = Column(DateTime, nullable=True)

    notifications_enabled = Column(Boolean, nullable=False, default=True)
    digest_enabled = Column(Boolean, nullable=False, default=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc)
    )
