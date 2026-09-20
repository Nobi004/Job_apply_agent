"""Experiments + retention models."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String, Text

from .base import Base


def _utcnow():
    return datetime.now(timezone.utc)


class Experiment(Base):
    __tablename__ = "experiments"

    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    primary_metric = Column(String(100), default="activation")
    variants_json = Column(Text, default='["a", "b"]')
    status = Column(String(20), default="draft")
    created_at = Column(DateTime, default=_utcnow)


class ExperimentExposure(Base):
    __tablename__ = "experiment_exposures"

    id = Column(Integer, primary_key=True)
    experiment_id = Column(Integer, nullable=False, index=True)
    unit = Column(String(200), nullable=False)
    variant = Column(String(50), default="a")
    created_at = Column(DateTime, default=_utcnow)
