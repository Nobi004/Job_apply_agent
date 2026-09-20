"""Delivery models: recipients, views, deliveries."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text

from .base import Base


def _utcnow():
    return datetime.now(timezone.utc)


class ScheduleRecipient(Base):
    __tablename__ = "schedule_recipients"

    id = Column(Integer, primary_key=True)
    schedule_id = Column(Integer, ForeignKey("report_schedules.id", ondelete="CASCADE"), nullable=False, index=True)
    email = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=_utcnow)


class ScheduleDelivery(Base):
    __tablename__ = "schedule_deliveries"

    id = Column(Integer, primary_key=True)
    schedule_id = Column(Integer, ForeignKey("report_schedules.id", ondelete="CASCADE"), nullable=False, index=True)
    export_job_id = Column(Integer, nullable=True)
    status = Column(String(20), default="queued")
    created_at = Column(DateTime, default=_utcnow)


class SavedView(Base):
    __tablename__ = "saved_views"

    id = Column(Integer, primary_key=True)
    owner_id = Column(Integer, nullable=True)
    scope = Column(String(50), nullable=False)
    name = Column(String(200), nullable=False)
    filters_json = Column(Text, default="{}")
    created_at = Column(DateTime, default=_utcnow)
