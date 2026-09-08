"""Event system for pipeline triggers.

Provides a simple event bus for decoupled communication between modules.
"""

from .triggers import Event, EventBus, event_bus

__all__ = ["EventBus", "Event", "event_bus"]
