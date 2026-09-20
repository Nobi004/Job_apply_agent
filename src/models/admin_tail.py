"""Tail models: outbox, quality, cohorts."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String, Text

from .base import Base


def _utcnow():
    return datetime.now(timezone.utc)


class OutboxEvent(Base):
    __tablename__ = "outbox_events"

    id = Column(Integer, primary_key=True)
    event_id = Column(String(200), unique=True, nullable=False)
    event_name = Column(String(200), nullable=False)
    schema_version = Column(Integer, default=1)
    payload_json = Column(Text, default="{}")
    status = Column(String(20), default="pending")
    created_at = Column(DateTime, default=_utcnow)


class QualityFinding(Base):
    __tablename__ = "quality_findings"

    id = Column(Integer, primary_key=True)
    dimension = Column(String(100), default="")
    severity = Column(String(20), default="normal")
    detail = Column(Text, default="")
    status = Column(String(20), default="open")
    # Immutable document-version link: quarantine enforcement joins on these.
    application_id = Column(Integer, nullable=True, index=True)
    doc_type = Column(String(50), nullable=True)  # resume | cover_letter
    file_path = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_utcnow)


class ModelRelease(Base):
    __tablename__ = "model_releases"

    id = Column(Integer, primary_key=True)
    route = Column(String(100), nullable=False)
    version = Column(String(50), nullable=False)
    status = Column(String(20), default="draft")
    evaluation = Column(Text, default="{}")
    created_at = Column(DateTime, default=_utcnow)


class CohortSegment(Base):
    __tablename__ = "cohort_segments"

    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    rule_json = Column(Text, default="{}")
    created_by = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=_utcnow)
