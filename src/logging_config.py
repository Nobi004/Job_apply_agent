"""Structured logging configuration for CareerOS.

Provides JSON-formatted logging with context for all pipeline operations.
Enhanced with:
- Request context (request_id, user_id, method, path)
- Log rotation for file handlers
- Correlation IDs for distributed tracing
- Thread-local context for async safety
"""

import json
import contextvars
import logging
import logging.handlers
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

# Context-var storage for request context (async-safe; falls back to thread-local shape)
_request_ctx: contextvars.ContextVar[Dict[str, Any]] = contextvars.ContextVar(
    "careeros_request_ctx", default={}
)


class JSONFormatter(logging.Formatter):
    """JSON log formatter for structured logging."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        # Add request context from task-local
        ctx: Dict[str, Any] = _request_ctx.get() or {}
        if ctx:
            log_entry["request_id"] = ctx.get("request_id")
            log_entry["user_id"] = ctx.get("user_id")
            log_entry["method"] = ctx.get("method")
            log_entry["path"] = ctx.get("path")
            log_entry["client_ip"] = ctx.get("client_ip")

        # Add search_run_id from context
        search_run_id = ctx.get("search_run_id")
        if search_run_id:
            log_entry["search_run_id"] = search_run_id

        # Add extra fields from record
        for field in ("job_id", "application_id", "company", "source", "duration_ms"):
            val = getattr(record, field, None)
            if val is not None:
                log_entry[field] = val

        # Add exception info
        if record.exc_info and record.exc_info[0]:
            log_entry["exception"] = {  # type: ignore[assignment]
                "type": record.exc_info[0].__name__,
                "message": str(record.exc_info[1]),
                "traceback": logging.Formatter().formatException(record.exc_info),
            }

        return json.dumps(log_entry, default=str)


class HumanFormatter(logging.Formatter):
    """Human-readable log formatter for development."""

    def format(self, record: logging.LogRecord) -> str:
        ctx = _request_ctx.get() or {}
        request_id = (ctx.get("request_id") or "")[:8] if ctx else ""
        prefix = f"[{request_id}] " if request_id else ""
        try:
            asctime = self.formatTime(record)
        except Exception:
            asctime = ""

        return f"{prefix}{asctime} [{record.levelname}] {record.name}: {record.getMessage()}"


class ContextFilter(logging.Filter):
    """Filter that adds context to log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        ctx = _request_ctx.get() or {}
        for key, value in ctx.items():
            setattr(record, key, value)
        return True


# Global context filter
_context_filter = ContextFilter()


def setup_logging(
    level: str = "INFO",
    json_format: bool = False,
    log_file: Optional[str] = None,
    max_bytes: int = 10 * 1024 * 1024,  # 10MB
    backup_count: int = 5,
) -> None:
    """Configure structured logging for the application.

    Args:
        level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL).
        json_format: If True, use JSON formatter. Otherwise, use human-readable.
        log_file: Optional file path to write logs to.
        max_bytes: Max file size before rotation (default 10MB).
        backup_count: Number of rotated files to keep (default 5).
    """
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    # Remove existing handlers
    root_logger.handlers.clear()

    # Add context filter
    root_logger.addFilter(_context_filter)

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    if json_format:
        console_handler.setFormatter(JSONFormatter())
    else:
        console_handler.setFormatter(HumanFormatter())
    root_logger.addHandler(console_handler)

    # File handler with rotation (optional)
    if log_file:
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding="utf-8",
        )
        file_handler.setFormatter(JSONFormatter())
        root_logger.addHandler(file_handler)


def set_request_context(
    request_id: Optional[str] = None,
    user_id: Optional[int] = None,
    method: Optional[str] = None,
    path: Optional[str] = None,
    client_ip: Optional[str] = None,
) -> str:
    """Set request context for the current task (async-safe).

    Returns:
        The request_id (generated if not provided).
    """
    ctx = dict(_request_ctx.get() or {})

    if request_id is None:
        request_id = uuid.uuid4().hex[:16]

    ctx.update(
        {
            "request_id": request_id,
            "user_id": user_id,
            "method": method,
            "path": path,
            "client_ip": client_ip,
        }
    )
    _request_ctx.set(ctx)
    return request_id


def get_request_context() -> Dict[str, Any]:
    """Get the current request context."""
    return dict(_request_ctx.get() or {})


def clear_request_context() -> None:
    """Clear the current request context."""
    _request_ctx.set({})


def set_log_context(**kwargs) -> None:
    """Set additional context fields for all subsequent log records."""
    ctx = dict(_request_ctx.get() or {})
    ctx.update(kwargs)
    _request_ctx.set(ctx)


def clear_log_context() -> None:
    """Clear all context fields."""
    _request_ctx.set({})


def get_logger(name: str) -> logging.Logger:
    """Get a logger with the given name."""
    return logging.getLogger(name)
