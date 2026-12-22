"""One-time codes that link a Telegram chat to a user (stored hashed)."""

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String

from .base import Base


class TelegramLinkCode(Base):
    """Single-use, short-lived Telegram deep-link code."""

    __tablename__ = "telegram_link_codes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    code_hash = Column(String(64), nullable=False, unique=True)
    expires_at = Column(DateTime, nullable=False)  # naive UTC
    used_at = Column(DateTime, nullable=True)
