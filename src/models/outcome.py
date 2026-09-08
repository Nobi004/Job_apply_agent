"""Outcome model — tracks application results for learning."""

from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Text,
)
from sqlalchemy.orm import relationship

from .base import Base


class Outcome(Base):
    """Track application outcomes for learning and analytics."""

    __tablename__ = "outcomes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False, index=True)
    application_id = Column(Integer, ForeignKey("applications_v2.id", ondelete="CASCADE"), nullable=False, index=True)
    final_status = Column(Text)  # offer, rejected, withdrawn, no_response
    response_time_days = Column(Integer)
    interview_count = Column(Integer, default=0)
    offer_salary = Column(Float)
    rejection_reason = Column(Text)
    lessons_learned = Column(Text)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc)
    )

    application = relationship("Application", backref="outcome")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "application_id": self.application_id,
            "final_status": self.final_status,
            "response_time_days": self.response_time_days,
            "interview_count": self.interview_count,
            "offer_salary": self.offer_salary,
            "rejection_reason": self.rejection_reason,
            "lessons_learned": self.lessons_learned,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
