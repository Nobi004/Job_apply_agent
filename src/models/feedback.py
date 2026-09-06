"""Feedback model — user ratings on match quality."""
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Column, ForeignKey, Integer, String, Float, DateTime, Text
from sqlalchemy.orm import relationship

from .base import Base


class MatchFeedback(Base):
    """User feedback on match quality.

    Stores ratings and reasons for why a match was good or bad,
    enabling calibration of the matching system.
    """
    __tablename__ = "match_feedback"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    candidate_id = Column(Integer, nullable=False, index=True)
    match_id = Column(Integer, nullable=False, index=True)
    job_id = Column(Integer, nullable=False, index=True)
    application_id = Column(Integer, nullable=True, index=True)

    rating = Column(Integer, nullable=False)  # 1-5: 1=poor, 5=excellent
    recommendation_followed = Column(Integer, nullable=True)  # 1=yes, 0=no
    reason = Column(Text, nullable=True)  # Free text: why this rating
    missing_signals = Column(Text, nullable=True)  # What the match missed
    preferred_action = Column(String(50), nullable=True)  # apply, skip, research

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
