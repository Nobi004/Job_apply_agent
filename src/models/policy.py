from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Text,
)

from .base import Base


class AgentPolicy(Base):
    """User-defined automation policies."""

    __tablename__ = "agent_policies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    candidate_id = Column(Integer, ForeignKey("candidate_profiles.id"), nullable=False)
    name = Column(Text, nullable=False)
    max_applications_per_day = Column(Integer, default=10)
    min_match_score = Column(Float, default=70)
    min_salary = Column(Float)
    remote_only = Column(Boolean, default=False)
    allowed_roles = Column(Text)  # Comma-separated
    excluded_companies = Column(Text)  # Comma-separated
    require_human_approval = Column(Boolean, default=True)
    auto_apply_if_score = Column(Float)  # Auto-apply above this score
    auto_apply_if_experience_fit = Column(Text)  # high, medium, low
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Outcome(Base):
    """Track application outcomes for learning."""

    __tablename__ = "outcomes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    application_id = Column(Integer, ForeignKey("applications_v2.id"), nullable=False)
    final_status = Column(Text)  # offer, rejected, withdrawn
    response_time_days = Column(Integer)
    interview_count = Column(Integer, default=0)
    offer_salary = Column(Float)
    rejection_reason = Column(Text)
    lessons_learned = Column(Text)  # What worked/didn't
    created_at = Column(DateTime, default=datetime.utcnow)
