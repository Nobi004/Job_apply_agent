"""Event bus and triggers for pipeline events.

Provides decoupled event-driven communication between modules.
Supports both in-memory pub/sub and persistent database storage.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class Event:
    """An event that can be published and subscribed to."""
    name: str
    data: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    source: str = ""
    user_id: Optional[int] = None


class EventBus:
    """Simple in-process event bus for module communication."""

    def __init__(self):
        self._subscribers: Dict[str, List[Callable]] = {}
        self._history: List[Event] = []

    def subscribe(self, event_name: str, handler: Callable) -> None:
        """Subscribe to an event."""
        if event_name not in self._subscribers:
            self._subscribers[event_name] = []
        self._subscribers[event_name].append(handler)

    def unsubscribe(self, event_name: str, handler: Callable) -> None:
        """Unsubscribe from an event."""
        if event_name in self._subscribers:
            self._subscribers[event_name] = [
                h for h in self._subscribers[event_name] if h != handler
            ]

    def publish(self, event: Event) -> None:
        """Publish an event to all subscribers."""
        self._history.append(event)
        handlers = self._subscribers.get(event.name, [])

        for handler in handlers:
            try:
                handler(event)
            except Exception as e:
                logger.error(
                    f"Error in event handler for '{event.name}': {e}",
                    exc_info=True,
                )

    def emit(
        self, event_name: str, data: Optional[Dict[str, Any]] = None,
        source: str = "", user_id: Optional[int] = None,
    ) -> None:
        """Convenience method to create and publish an event."""
        event = Event(name=event_name, data=data or {}, source=source, user_id=user_id)
        self.publish(event)

    def get_history(self, event_name: Optional[str] = None) -> List[Event]:
        """Get event history, optionally filtered by name."""
        if event_name:
            return [e for e in self._history if e.name == event_name]
        return list(self._history)

    def clear_history(self) -> None:
        """Clear event history."""
        self._history.clear()


class PersistentEventBus(EventBus):
    """Event bus that persists events to the database.

    Wraps the in-memory EventBus and adds database persistence.
    Events are published in-memory first (for subscribers), then
    asynchronously persisted to the domain_events table.
    """

    def __init__(self, session_factory=None):
        super().__init__()
        self._session_factory = session_factory

    def set_session_factory(self, session_factory) -> None:
        """Set the session factory for database persistence."""
        self._session_factory = session_factory

    def publish(self, event: Event) -> None:
        """Publish event in-memory and persist to database."""
        # In-memory pub/sub (fast path)
        super().publish(event)

        # Persist to database (best-effort)
        if self._session_factory:
            try:
                self._persist_event(event)
            except Exception as e:
                logger.warning("Failed to persist event '%s': %s", event.name, e)

    def _persist_event(self, event: Event) -> None:
        """Write event to the domain_events table."""
        from ..models.event import DomainEvent

        session = self._session_factory()
        try:
            record = DomainEvent(
                event_name=event.name,
                source=event.source,
                data=json.dumps(event.data, default=str),
                user_id=event.user_id,
                created_at=event.timestamp,
            )
            session.add(record)
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def get_history_from_db(
        self,
        event_name: Optional[str] = None,
        user_id: Optional[int] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """Query event history from the database."""
        from ..models.event import DomainEvent

        session = self._session_factory()
        try:
            query = session.query(DomainEvent)
            if event_name:
                query = query.filter(DomainEvent.event_name == event_name)
            if user_id is not None:
                query = query.filter(DomainEvent.user_id == user_id)

            records = query.order_by(
                DomainEvent.created_at.desc()
            ).offset(offset).limit(limit).all()

            return [
                {
                    "id": r.id,
                    "event_name": r.event_name,
                    "source": r.source,
                    "data": json.loads(r.data) if r.data else {},
                    "user_id": r.user_id,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in records
            ]
        finally:
            session.close()

    def get_event_counts(self, user_id: Optional[int] = None) -> Dict[str, int]:
        """Get event counts grouped by event name."""
        from ..models.event import DomainEvent
        from sqlalchemy import func

        session = self._session_factory()
        try:
            query = session.query(
                DomainEvent.event_name,
                func.count(DomainEvent.id).label("count"),
            )
            if user_id is not None:
                query = query.filter(DomainEvent.user_id == user_id)

            rows = query.group_by(DomainEvent.event_name).all()
            return {row.event_name: row.count for row in rows}
        finally:
            session.close()


# Predefined event names
class Events:
    """Constants for event names."""
    JOB_DISCOVERED = "job_discovered"
    JOB_SCORED = "job_scored"
    JOB_SAVED = "job_saved"
    APPLICATION_CREATED = "application_created"
    APPLICATION_STATUS_CHANGED = "application_status_changed"
    APPLICATION_APPROVED = "application_approved"
    APPLICATION_SUBMITTED = "application_submitted"
    APPLICATION_REJECTED = "application_rejected"
    DOCUMENT_GENERATED = "document_generated"
    DOCUMENT_APPROVED = "document_approved"
    OUTCOME_RECORDED = "outcome_recorded"
    MATCH_FEEDBACK = "match_feedback"
    CONTACT_DISCOVERED = "contact_discovered"
    OUTREACH_GENERATED = "outreach_generated"
    FOLLOWUP_SCHEDULED = "followup_scheduled"
    FOLLOWUP_DUE = "followup_due"
    INTERVIEW_SCHEDULED = "interview_scheduled"
    PIPELINE_STARTED = "pipeline_started"
    PIPELINE_COMPLETED = "pipeline_completed"
    POLICY_BLOCKED = "policy_blocked"
    POLICY_APPROVED = "policy_approved"


# Default event bus instance (persistent if session_factory is set)
event_bus = PersistentEventBus()
