"""Scheduled job functions — pipeline search and follow-up checks."""

from __future__ import annotations

import logging
from typing import Any, Optional

logger = logging.getLogger(__name__)


def scheduled_search_job(
    search_func: Optional[Any] = None,
    config: Optional[dict] = None,
):
    """Scheduled job: run the job search pipeline.

    This is a template function that gets wired up with the actual
    search implementation when the scheduler is configured.
    """
    logger.info("Running scheduled job search...")
    try:
        if search_func:
            search_func()
        else:
            logger.info("No search function configured — skipping")
    except Exception as e:
        logger.error("Scheduled search failed: %s", e)


def scheduled_followup_check(
    followup_func: Optional[Any] = None,
    notification_func: Optional[Any] = None,
):
    """Scheduled job: check for due follow-ups and send reminders.

    This is a template function that gets wired up with the actual
    follow-up engine when the scheduler is configured.
    """
    logger.info("Running scheduled follow-up check...")
    try:
        if followup_func:
            followups = followup_func()
            if notification_func and followups:
                for f in followups:
                    notification_func(
                        contact=f.get("contact_name", ""),
                        company=f.get("company", ""),
                        days=f.get("days_since", 0),
                    )
        else:
            logger.info("No follow-up function configured — skipping")
    except Exception as e:
        logger.error("Scheduled follow-up check failed: %s", e)


def scheduled_digest_job(
    digest_func: Optional[Any] = None,
    user_email: str = "",
):
    """Scheduled job: send daily email digest."""
    logger.info("Running scheduled daily digest...")
    try:
        if digest_func and user_email:
            digest_func(user_email)
        else:
            logger.info("No digest function or email configured — skipping")
    except Exception as e:
        logger.error("Scheduled digest failed: %s", e)


def scheduled_career_strategy(
    strategy_func: Optional[Any] = None,
    notification_func: Optional[Any] = None,
):
    """Scheduled job: run career strategy analysis and send insights.

    This is a template function that gets wired up with the actual
    CareerStrategyAgent when the scheduler is configured.
    """
    logger.info("Running scheduled career strategy analysis...")
    try:
        if strategy_func:
            strategy = strategy_func()
            if notification_func and strategy:
                notification_func(strategy)
        else:
            logger.info("No strategy function configured — skipping")
    except Exception as e:
        logger.error("Scheduled career strategy failed: %s", e)
