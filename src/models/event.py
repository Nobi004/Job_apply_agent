"""Domain event model for persistent event store."""

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, Text

from .base import Base


class DomainEvent(Base):
    """Persistent domain event stored in PostgreSQL/SQLite.

    Every event published through the EventBus is persisted here
    for audit, replay, and analytics.
    """

    __tablename__ = "domain_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    event_name = Column(Text, nullable=False, index=True)
    source = Column(Text, default="")
    data = Column(Text, default="{}")  # JSON-serialized event data
    user_id = Column(Integer, nullable=True, index=True)  # Optional user context
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
