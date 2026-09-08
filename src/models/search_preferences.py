"""Search Preferences model — per-user search configuration."""

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, Text

from .base import Base


class SearchPreferences(Base):
    """User search preferences for personalized job discovery."""

    __tablename__ = "search_preferences"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True, unique=True)

    # Schedule
    frequency = Column(Text, nullable=False, default="daily")  # daily, every_2_days
    preferred_hour = Column(Integer, nullable=False, default=9)
    timezone = Column(Text, nullable=False, default="Asia/Dhaka")

    # Search parameters
    keywords = Column(Text, default="")  # Comma-separated target roles/keywords
    sources = Column(Text, default="")  # Comma-separated source identifiers
    min_match_score = Column(Float, nullable=False, default=70.0)
    max_results_per_search = Column(Integer, nullable=False, default=10)

    # Schedule tracking
    last_run_at = Column(DateTime, nullable=True)
    next_run_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc)
    )
