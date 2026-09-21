"""Analytics + governance models: snapshots, schedules, flags."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String, Text

from .base import Base


def _utcnow():
    return datetime.now(timezone.utc)


class AggregateSnapshot(Base):
    __tablename__ = "aggregate_snapshots"

    id = Column(Integer, primary_key=True)
    metric_id = Column(String(100), nullable=False, index=True)
    metric_version = Column(String(20), default="v1")
    period = Column(String(30), default="30d")
    numerator = Column(Integer, default=0)
    denominator = Column(Integer, default=0)
    coverage = Column(Integer, default=0)  # percent known-status
    computed_at = Column(DateTime, default=_utcnow)


class ReportSchedule(Base):
    __tablename__ = "report_schedules"

    id = Column(Integer, primary_key=True)
    report = Column(String(50), nullable=False)
    cadence = Column(String(20), default="weekly")
    owner_id = Column(Integer, nullable=True)
    status = Column(String(20), default="active")
    last_run_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_utcnow)


class FlagVersion(Base):
    __tablename__ = "flag_versions"

    id = Column(Integer, primary_key=True)
    flag = Column(String(100), nullable=False, index=True)
    version = Column(Integer, default=1)
    value_json = Column(Text, default="{}")
    owner = Column(String(100), default="")
    created_at = Column(DateTime, default=_utcnow)
