"""Sentry error tracking setup."""

from __future__ import annotations

import logging
from typing import Optional

logger = logging.getLogger(__name__)


def init_sentry(
    dsn: str = "",
    environment: str = "development",
    traces_sample_rate: float = 0.1,
    release: Optional[str] = None,
):
    """Initialize Sentry error tracking.

    Args:
        dsn: Sentry DSN. If empty, Sentry is not initialized.
        environment: deployment environment name.
        traces_sample_rate: percentage of transactions to trace (0.0-1.0).
            Overridden by SENTRY_TRACES_SAMPLE_RATE env var if set.
        release: application release version.
    """
    if not dsn:
        logger.info("Sentry DSN not configured — error tracking disabled")
        return

    import os

    env_rate = os.environ.get("SENTRY_TRACES_SAMPLE_RATE")
    if env_rate is not None:
        try:
            traces_sample_rate = float(env_rate)
        except ValueError:
            pass

    try:
        import sentry_sdk
        from sentry_sdk.integrations.fastapi import FastApiIntegration

        integrations = [FastApiIntegration()]

        sentry_sdk.init(
            dsn=dsn,
            environment=environment,
            traces_sample_rate=traces_sample_rate,
            release=release,
            integrations=integrations,
            send_default_pii=False,
            max_breadcrumbs=50,
        )
        logger.info("Sentry initialized for environment: %s", environment)
    except ImportError:
        logger.warning("sentry-sdk not installed — error tracking disabled")
    except Exception as e:
        logger.error("Failed to initialize Sentry: %s", e)


def capture_exception(error: Exception, context: Optional[dict] = None):
    """Capture an exception with additional context."""
    try:
        import sentry_sdk

        with sentry_sdk.push_scope() as scope:
            if context:
                for key, value in context.items():
                    scope.set_extra(key, value)
            sentry_sdk.capture_exception(error)
    except Exception:
        pass


def capture_message(message: str, level: str = "info"):
    """Capture a message event."""
    try:
        import sentry_sdk

        sentry_sdk.capture_message(message, level=level)  # type: ignore[arg-type]
    except Exception:
        pass
