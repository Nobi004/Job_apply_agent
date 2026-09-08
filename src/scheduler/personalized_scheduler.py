"""Personalized scheduler — checks for due users and triggers searches."""

from __future__ import annotations

import logging
from typing import Callable

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

logger = logging.getLogger(__name__)


class PersonalizedScheduler:
    """Lightweight scheduler that periodically checks for due users."""

    def __init__(self, session_factory: Callable):
        """
        Args:
            session_factory: Callable that returns a new SQLAlchemy Session.
        """
        self.session_factory = session_factory
        self.scheduler = AsyncIOScheduler()
        self._running = False

    async def _tick(self):
        """Check for due users and run their searches."""
        from ..search.service import PersonalizedSearchService

        session = self.session_factory()
        try:
            service = PersonalizedSearchService(session)
            due_users = service.get_due_users()

            if due_users:
                logger.info("Found %d due users: %s", len(due_users), due_users)

            for user_id in due_users:
                try:
                    logger.info("Running search for user %d", user_id)
                    search_run = await service.run_for_user(user_id)
                    session.commit()
                    logger.info(
                        "User %d search complete: status=%s matched=%d",
                        user_id,
                        search_run.status,
                        search_run.jobs_matched,
                    )
                except Exception as e:
                    logger.exception("Search failed for user %d: %s", user_id, e)
                    session.rollback()

        except Exception as e:
            logger.exception("Scheduler tick failed: %s", e)
        finally:
            session.close()

    def start(self, interval_minutes: int = 5):
        """Start the scheduler. Checks every `interval_minutes`."""
        if self._running:
            logger.warning("Scheduler already running")
            return

        self.scheduler.add_job(
            self._tick,
            trigger=IntervalTrigger(minutes=interval_minutes),
            id="personalized_search_tick",
            replace_existing=True,
        )
        self.scheduler.start()
        self._running = True
        logger.info("Personalized scheduler started (interval=%dm)", interval_minutes)

    def stop(self):
        """Stop the scheduler gracefully."""
        if self._running:
            self.scheduler.shutdown(wait=False)
            self._running = False
            logger.info("Personalized scheduler stopped")
