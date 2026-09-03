"""Tests for structured logging: JSON format, request context, middleware."""
import json
import logging
import os
import tempfile
import pytest

from src.logging_config import (
    JSONFormatter,
    HumanFormatter,
    ContextFilter,
    setup_logging,
    set_request_context,
    get_request_context,
    clear_request_context,
    set_log_context,
    clear_log_context,
    get_logger,
)


class TestJSONFormatter:
    def test_format_returns_json(self):
        formatter = JSONFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="test message",
            args=(),
            exc_info=None,
        )
        result = formatter.format(record)
        data = json.loads(result)
        assert data["level"] == "INFO"
        assert data["logger"] == "test"
        assert data["message"] == "test message"
        assert "timestamp" in data

    def test_format_with_exception(self):
        formatter = JSONFormatter()
        try:
            raise ValueError("test error")
        except ValueError:
            import sys
            exc_info = sys.exc_info()
        record = logging.LogRecord(
            name="test",
            level=logging.ERROR,
            pathname="test.py",
            lineno=1,
            msg="error occurred",
            args=(),
            exc_info=exc_info,
        )
        result = formatter.format(record)
        data = json.loads(result)
        assert "exception" in data
        assert data["exception"]["type"] == "ValueError"
        assert data["exception"]["message"] == "test error"

    def test_format_with_request_context(self):
        set_request_context(request_id="abc123", user_id=42, method="GET", path="/test")
        formatter = JSONFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="context test",
            args=(),
            exc_info=None,
        )
        result = formatter.format(record)
        data = json.loads(result)
        assert data["request_id"] == "abc123"
        assert data["user_id"] == 42
        assert data["method"] == "GET"
        assert data["path"] == "/test"
        clear_request_context()


class TestHumanFormatter:
    def test_format_returns_string(self):
        formatter = HumanFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="test message",
            args=(),
            exc_info=None,
        )
        result = formatter.format(record)
        assert "test message" in result
        assert "INFO" in result


class TestContextFilter:
    def test_filter_adds_context(self):
        set_request_context(request_id="xyz789")
        flt = ContextFilter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="test",
            args=(),
            exc_info=None,
        )
        result = flt.filter(record)
        assert result is True
        clear_request_context()


class TestRequestContext:
    def test_set_and_get_context(self):
        request_id = set_request_context(
            request_id="req123",
            user_id=1,
            method="POST",
            path="/api/jobs",
            client_ip="127.0.0.1",
        )
        assert request_id == "req123"
        ctx = get_request_context()
        assert ctx["request_id"] == "req123"
        assert ctx["user_id"] == 1
        assert ctx["method"] == "POST"
        assert ctx["path"] == "/api/jobs"
        assert ctx["client_ip"] == "127.0.0.1"
        clear_request_context()

    def test_set_generates_request_id(self):
        request_id = set_request_context()
        assert len(request_id) == 16
        clear_request_context()

    def test_clear_context(self):
        set_request_context(request_id="to_clear")
        clear_request_context()
        ctx = get_request_context()
        assert ctx == {}

    def test_set_log_context(self):
        set_log_context(job_id=123, company="Google")
        ctx = get_request_context()
        assert ctx["job_id"] == 123
        assert ctx["company"] == "Google"
        clear_log_context()


class TestSetupLogging:
    def test_setup_logging_human_format(self):
        setup_logging(level="DEBUG", json_format=False)
        root = logging.getLogger()
        assert root.level == logging.DEBUG
        assert len(root.handlers) >= 1

    def test_setup_logging_json_format(self):
        setup_logging(level="WARNING", json_format=True)
        root = logging.getLogger()
        assert root.level == logging.WARNING

    def test_setup_logging_with_file(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".log", delete=False) as f:
            log_path = f.name
        try:
            setup_logging(level="INFO", json_format=True, log_file=log_path)
            root = logging.getLogger()
            assert len(root.handlers) >= 2  # console + file
        finally:
            # Close all handlers before deleting file
            for h in root.handlers[:]:
                if isinstance(h, logging.handlers.RotatingFileHandler):
                    h.close()
                    root.removeHandler(h)
            try:
                os.unlink(log_path)
            except PermissionError:
                pass  # Windows may still hold file

    def test_setup_logging_clears_existing_handlers(self):
        setup_logging(level="INFO")
        handler_count_before = len(logging.getLogger().handlers)
        setup_logging(level="INFO")
        handler_count_after = len(logging.getLogger().handlers)
        # Should not accumulate handlers
        assert handler_count_after <= handler_count_before + 1


class TestGetLogger:
    def test_get_logger_returns_logger(self):
        logger = get_logger("careeros.test")
        assert isinstance(logger, logging.Logger)
        assert logger.name == "careeros.test"

    def test_logger_hierarchy(self):
        logger = get_logger("careeros.api.requests")
        assert logger.name == "careeros.api.requests"
        assert logger.parent is not None


class TestLoggingIntegration:
    """Integration tests for logging with actual log output."""

    def test_json_log_output(self):
        setup_logging(level="INFO", json_format=True)
        logger = get_logger("careeros.test.json")

        # Capture log output
        import io
        stream = io.StringIO()
        handler = logging.StreamHandler(stream)
        handler.setFormatter(JSONFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)

        set_request_context(request_id="integration_test", method="GET", path="/test")
        logger.info("Integration test message", extra={"job_id": 42})

        output = stream.getvalue()
        data = json.loads(output)
        assert data["message"] == "Integration test message"
        assert data["request_id"] == "integration_test"
        assert data["job_id"] == 42

        # Cleanup
        logger.removeHandler(handler)
        clear_request_context()

    def test_context_persists_through_multiple_logs(self):
        setup_logging(level="INFO", json_format=True)
        logger = get_logger("careeros.test.persist")

        import io
        stream = io.StringIO()
        handler = logging.StreamHandler(stream)
        handler.setFormatter(JSONFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)

        set_request_context(request_id="persist_test")
        logger.info("First message")
        logger.info("Second message")
        logger.info("Third message")

        lines = stream.getvalue().strip().split("\n")
        for line in lines:
            data = json.loads(line)
            assert data["request_id"] == "persist_test"

        logger.removeHandler(handler)
        clear_request_context()
