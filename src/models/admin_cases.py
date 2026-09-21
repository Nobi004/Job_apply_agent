"""Export job + pause state + support case models."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text

from .base import Base


def _utcnow():
    return datetime.now(timezone.utc)


class ExportJob(Base):
    __tablename__ = "export_jobs"

    id = Column(Integer, primary_key=True)
    report = Column(String(50), nullable=False)
    format = Column(String(10), default="csv")
    status = Column(String(20), default="completed")
    row_count = Column(Integer, default=0)
    checksum = Column(String(64), default="")
    content = Column(Text, default="")  # bounded sprint storage; file backend later
    requester_id = Column(Integer, ForeignKey("admin_principals.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    expires_at = Column(DateTime, nullable=True)


class PauseState(Base):
    __tablename__ = "pause_states"

    id = Column(Integer, primary_key=True)
    scope = Column(String(100), unique=True, nullable=False)
    paused = Column(Integer, default=0)
    reason = Column(Text, default="")
    actor = Column(String(100), default="")
    updated_at = Column(DateTime, default=_utcnow)


class SupportCase(Base):
    __tablename__ = "support_cases"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=False, index=True)
    category = Column(String(50), default="general")
    severity = Column(String(20), default="normal")
    status = Column(String(20), default="open")
    assignee_id = Column(Integer, ForeignKey("admin_principals.id", ondelete="SET NULL"), nullable=True)
    summary = Column(Text, default="")
    created_at = Column(DateTime, default=_utcnow)


class CaseEvent(Base):
    __tablename__ = "case_events"

    id = Column(Integer, primary_key=True)
    case_id = Column(Integer, ForeignKey("support_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_id = Column(Integer, nullable=True)
    kind = Column(String(30), default="note")  # note/customer-visible/action
    body = Column(Text, default="")
    created_at = Column(DateTime, default=_utcnow)


class DataRequest(Base):
    __tablename__ = "data_requests"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=False, index=True)
    type = Column(String(30), default="deletion")
    status = Column(String(30), default="completed")
    created_at = Column(DateTime, default=_utcnow)


class DeletionTombstone(Base):
    __tablename__ = "deletion_tombstones"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, unique=True, nullable=False)
    email_hash = Column(String(64), default="")
    deleted_at = Column(DateTime, default=_utcnow)


class Incident(Base):
    __tablename__ = "incidents"

    id = Column(Integer, primary_key=True)
    title = Column(Text, default="")
    severity = Column(String(20), default="normal")
    status = Column(String(20), default="open")
    created_at = Column(DateTime, default=_utcnow)


class IncidentEvent(Base):
    __tablename__ = "incident_events"

    id = Column(Integer, primary_key=True)
    incident_id = Column(Integer, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_id = Column(Integer, nullable=True)
    body = Column(Text, default="")
    created_at = Column(DateTime, default=_utcnow)
