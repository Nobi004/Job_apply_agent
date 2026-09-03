"""Tests for event system and structured logging."""
import pytest
from src.events.triggers import EventBus, Event, Events


class TestEventBus:
    def test_subscribe_and_publish(self):
        bus = EventBus()
        received = []

        def handler(event):
            received.append(event)

        bus.subscribe("test_event", handler)
        bus.publish(Event(name="test_event", data={"key": "value"}))

        assert len(received) == 1
        assert received[0].name == "test_event"
        assert received[0].data["key"] == "value"

    def test_multiple_subscribers(self):
        bus = EventBus()
        received1 = []
        received2 = []

        bus.subscribe("test_event", lambda e: received1.append(e))
        bus.subscribe("test_event", lambda e: received2.append(e))

        bus.publish(Event(name="test_event"))

        assert len(received1) == 1
        assert len(received2) == 1

    def test_unsubscribe(self):
        bus = EventBus()
        received = []

        def handler(event):
            received.append(event)

        bus.subscribe("test_event", handler)
        bus.unsubscribe("test_event", handler)
        bus.publish(Event(name="test_event"))

        assert len(received) == 0

    def test_emit_convenience(self):
        bus = EventBus()
        received = []

        bus.subscribe("job_discovered", lambda e: received.append(e))
        bus.emit("job_discovered", data={"title": "AI Engineer"}, source="scraper")

        assert len(received) == 1
        assert received[0].data["title"] == "AI Engineer"
        assert received[0].source == "scraper"

    def test_event_history(self):
        bus = EventBus()
        bus.emit("event_a")
        bus.emit("event_b")
        bus.emit("event_a")

        all_history = bus.get_history()
        assert len(all_history) == 3

        a_history = bus.get_history("event_a")
        assert len(a_history) == 2

    def test_clear_history(self):
        bus = EventBus()
        bus.emit("test_event")
        bus.clear_history()
        assert len(bus.get_history()) == 0

    def test_handler_exception_does_not_break_others(self):
        bus = EventBus()
        received = []

        def bad_handler(event):
            raise ValueError("oops")

        def good_handler(event):
            received.append(event)

        bus.subscribe("test_event", bad_handler)
        bus.subscribe("test_event", good_handler)
        bus.publish(Event(name="test_event"))

        assert len(received) == 1

    def test_no_subscribers(self):
        bus = EventBus()
        # Should not raise
        bus.publish(Event(name="no_subscribers"))

    def test_events_constants(self):
        assert Events.JOB_DISCOVERED == "job_discovered"
        assert Events.APPLICATION_CREATED == "application_created"
        assert Events.PIPELINE_STARTED == "pipeline_started"


class TestEventTriggers:
    def test_job_discovered_event(self):
        bus = EventBus()
        jobs = []

        bus.subscribe(Events.JOB_DISCOVERED, lambda e: jobs.append(e.data))
        bus.emit(Events.JOB_DISCOVERED, {"title": "ML Engineer", "company": "Meta"})

        assert len(jobs) == 1
        assert jobs[0]["title"] == "ML Engineer"

    def test_application_created_event(self):
        bus = EventBus()
        apps = []

        bus.subscribe(Events.APPLICATION_CREATED, lambda e: apps.append(e.data))
        bus.emit(Events.APPLICATION_CREATED, {"job_id": 1, "status": "discovered"})

        assert len(apps) == 1
        assert apps[0]["job_id"] == 1

    def test_followup_scheduled_event(self):
        bus = EventBus()
        followups = []

        bus.subscribe(Events.FOLLOWUP_SCHEDULED, lambda e: followups.append(e.data))
        bus.emit(Events.FOLLOWUP_SCHEDULED, {"contact_name": "John", "days": 7})

        assert len(followups) == 1
        assert followups[0]["contact_name"] == "John"


class TestStructuredLogging:
    def test_json_formatter(self):
        from src.logging_config import JSONFormatter
        import logging

        formatter = JSONFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Test message",
            args=(),
            exc_info=None,
        )
        output = formatter.format(record)

        import json
        parsed = json.loads(output)
        assert parsed["level"] == "INFO"
        assert parsed["message"] == "Test message"
        assert "timestamp" in parsed

    def test_context_filter(self):
        from src.logging_config import set_request_context, clear_request_context
        import logging

        set_request_context(request_id="test123")
        from src.logging_config import _context_filter
        record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="", lineno=0,
            msg="test", args=(), exc_info=None,
        )
        _context_filter.filter(record)

        assert record.request_id == "test123"
        clear_request_context()

    def test_clear_context(self):
        from src.logging_config import set_request_context, clear_request_context
        import logging

        set_request_context(request_id="to_clear")
        clear_request_context()

        from src.logging_config import _context_filter
        record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="", lineno=0,
            msg="test", args=(), exc_info=None,
        )
        _context_filter.filter(record)
        assert not hasattr(record, "request_id") or getattr(record, "request_id", None) is None
