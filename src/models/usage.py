"""New models for Sprint 7F: UserUsage, OutreachTemplate, MarketSnapshot."""
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Float, ForeignKey, Text, JSON

from .base import Base


class UserUsage(Base):
    """Track user feature usage for analytics."""
    __tablename__ = "user_usage"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    feature = Column(String(100), nullable=False)
    count = Column(Integer, nullable=False, default=1)
    last_used = Column(DateTime, nullable=True)
    metadata_ = Column("metadata", JSON, nullable=True)
    created_at = Column(DateTime, nullable=True)

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        now = datetime.now(timezone.utc)
        if self.count is None:
            self.count = 1
        if self.last_used is None:
            self.last_used = now
        if self.created_at is None:
            self.created_at = now


class OutreachTemplate(Base):
    """Saved outreach message templates."""
    __tablename__ = "outreach_templates"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    channel = Column(String(50), nullable=False)
    subject_template = Column(String(500), nullable=True)
    body_template = Column(Text, nullable=False)
    tone = Column(String(50), nullable=False, default="professional")
    variables = Column(JSON, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    use_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, nullable=True)

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        now = datetime.now(timezone.utc)
        if self.tone is None:
            self.tone = "professional"
        if self.is_active is None:
            self.is_active = True
        if self.use_count is None:
            self.use_count = 0
        if self.created_at is None:
            self.created_at = now
        if self.updated_at is None:
            self.updated_at = now


class MarketSnapshot(Base):
    """Periodic market intelligence snapshots."""
    __tablename__ = "market_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    snapshot_date = Column(DateTime, nullable=False, index=True)
    total_jobs = Column(Integer, nullable=False, default=0)
    top_skills = Column(JSON, nullable=True)
    avg_salary_min = Column(Float, nullable=True)
    avg_salary_max = Column(Float, nullable=True)
    remote_pct = Column(Float, nullable=True)
    visa_sponsorship_pct = Column(Float, nullable=True)
    source_breakdown = Column(JSON, nullable=True)
    created_at = Column(DateTime, nullable=True)

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        if self.total_jobs is None:
            self.total_jobs = 0
        if self.created_at is None:
            self.created_at = datetime.now(timezone.utc)


class SavedSearch(Base):
    """User's saved job searches with alerts."""
    __tablename__ = "saved_searches"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    search_params = Column(JSON, nullable=False)
    alert_enabled = Column(Boolean, nullable=False, default=False)
    alert_frequency = Column(String(50), nullable=False, default="daily")
    last_alerted = Column(DateTime, nullable=True)
    result_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, nullable=True)

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        now = datetime.now(timezone.utc)
        if self.alert_enabled is None:
            self.alert_enabled = False
        if self.alert_frequency is None:
            self.alert_frequency = "daily"
        if self.result_count is None:
            self.result_count = 0
        if self.created_at is None:
            self.created_at = now
        if self.updated_at is None:
            self.updated_at = now
