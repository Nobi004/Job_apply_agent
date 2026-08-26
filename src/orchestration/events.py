"""Event Bus — Publish/subscribe for pipeline events.

Decoupled event system for pipeline lifecycle, job status changes,
and system notifications.
"""
from __future__ import annotations

import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class Event:
    event_type: str
    data: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = 0.0
    source: str = ""

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = time.time()

    def to_dict(self) -> dict:
        return {
            "event_type": self.event_type,
            "data": self.data,
            "timestamp": self.timestamp,
            "source": self.source,
        }


class EventBus:
    """In-process publish/subscribe event bus."""

    def __init__(self):
        self._subscribers: Dict[str, List[Callable]] = defaultdict(list)
        self._history: List[Event] = []
        self._max_history = 1000

    def subscribe(self, event_type: str, handler: Callable) -> None:
        """Subscribe to an event type.

        Args:
            event_type: Event name (e.g., "pipeline.started", "stage.completed").
            handler: Callable that receives an Event object.
        """
        self._subscribers[event_type].append(handler)

    def unsubscribe(self, event_type: str, handler: Callable) -> bool:
        """Unsubscribe from an event type."""
        if event_type in self._subscribers:
            try:
                self._subscribers[event_type].remove(handler)
                return True
            except ValueError:
                pass
        return False

    def publish(self, event: Event) -> int:
        """Publish an event to all subscribers.

        Returns:
            Number of handlers that processed the event.
        """
        self._history.append(event)
        if len(self._history) > self._max_history:
            self._history = self._history[-self._max_history:]

        count = 0
        # Exact match handlers
        for handler in self._subscribers.get(event.event_type, []):
            try:
                handler(event)
                count += 1
            except Exception as e:
                logger.error("Handler error for %s: %s", event.event_type, e)

        # Wildcard handlers
        for handler in self._subscribers.get("*", []):
            try:
                handler(event)
                count += 1
            except Exception as e:
                logger.error("Wildcard handler error: %s", e)

        return count

    def emit(self, event_type: str, data: Optional[Dict] = None, source: str = "") -> int:
        """Shorthand to publish an event."""
        return self.publish(Event(event_type=event_type, data=data or {}, source=source))

    def get_history(
        self, event_type: Optional[str] = None, limit: int = 50
    ) -> List[Event]:
        """Get event history."""
        events = self._history
        if event_type:
            events = [e for e in events if e.event_type == event_type]
        return events[-limit:]

    def subscriber_count(self, event_type: str) -> int:
        """Get number of subscribers for an event type."""
        return len(self._subscribers.get(event_type, []))

    def clear_history(self) -> None:
        """Clear event history."""
        self._history.clear()

    def clear_all(self) -> None:
        """Clear all subscribers and history."""
        self._subscribers.clear()
        self._history.clear()
