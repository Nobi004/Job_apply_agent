"""Event bus and triggers for pipeline events.

Provides decoupled event-driven communication between modules.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class Event:
    """An event that can be published and subscribed to."""
    name: str
    data: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    source: str = ""


class EventBus:
    """Simple in-process event bus for module communication."""

    def __init__(self):
        self._subscribers: Dict[str, List[Callable]] = {}
        self._history: List[Event] = []

    def subscribe(self, event_name: str, handler: Callable) -> None:
        """Subscribe to an event.

        Args:
            event_name: Name of the event to subscribe to.
            handler: Callable that takes an Event as argument.
        """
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
        """Publish an event to all subscribers.

        Args:
            event: The event to publish.
        """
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
        self, event_name: str, data: Optional[Dict[str, Any]] = None, source: str = ""
    ) -> None:
        """Convenience method to create and publish an event.

        Args:
            event_name: Name of the event.
            data: Event data dictionary.
            source: Source module that emitted the event.
        """
        event = Event(name=event_name, data=data or {}, source=source)
        self.publish(event)

    def get_history(self, event_name: Optional[str] = None) -> List[Event]:
        """Get event history, optionally filtered by name."""
        if event_name:
            return [e for e in self._history if e.name == event_name]
        return list(self._history)

    def clear_history(self) -> None:
        """Clear event history."""
        self._history.clear()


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


# Default event bus instance
event_bus = EventBus()
