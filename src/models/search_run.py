"""Search Run model — records each personalized search execution."""

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, Text

from .base import Base


class SearchRun(Base):
    """Records a single search execution for a user."""

    __tablename__ = "search_runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    started_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    completed_at = Column(DateTime, nullable=True)
    status = Column(Text, nullable=False, default="running")  # running, completed, partial, failed, cancelled

    # Source metrics
    sources_attempted = Column(Integer, nullable=False, default=0)
    sources_succeeded = Column(Integer, nullable=False, default=0)

    # Job metrics
    jobs_discovered = Column(Integer, nullable=False, default=0)
    jobs_after_dedup = Column(Integer, nullable=False, default=0)
    jobs_after_history_filter = Column(Integer, nullable=False, default=0)
    jobs_matched = Column(Integer, nullable=False, default=0)
    jobs_notified = Column(Integer, nullable=False, default=0)

    # Error tracking
    error_message = Column(Text, nullable=True)
    duration_ms = Column(Integer, nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
