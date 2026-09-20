"""Standalone scheduler — runs as a separate container.

Periodically checks for due users and dispatches search tasks.
This process runs independently from the API server.
"""

from __future__ import annotations

import asyncio
import logging
import os
import signal
import sys

logger = logging.getLogger("careeros.worker.scheduler")


class StandaloneScheduler:
    """APScheduler-based scheduler that runs as a standalone process.

    Replaces the in-process PersonalizedScheduler that ran inside Uvicorn.
    """

    def __init__(self):
        from apscheduler.schedulers.asyncio import AsyncIOScheduler

        self.scheduler = AsyncIOScheduler()
        self._running = False
        self._tick_running = False
        self._interval = int(os.getenv("SCHEDULER_INTERVAL_MINUTES", "5"))

    async def _tick(self):
        """Check for due users and run their searches."""
        if self._tick_running:
            logger.warning("Scheduler tick already in progress; skipping overlapping tick")
            return
        self._tick_running = True
        try:
            await self._run_tick()
        finally:
            self._tick_running = False

    async def _run_tick(self):
        """Tick body (overlap-guarded by _tick wrapper above)."""
        from ..db import create_session
        from ..search.service import PersonalizedSearchService

        session = create_session()
        try:
            service = PersonalizedSearchService(session)
            due_users = service.get_due_users()

            if due_users:
                logger.info("Found %d due users: %s", len(due_users), due_users)

            for user_id in due_users:
                try:
                    from ..logging_config import set_log_context

                    set_log_context(user_id=user_id)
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

    def start(self):
        """Start the scheduler."""
        if self._running:
            logger.warning("Scheduler already running")
            return

        from apscheduler.triggers.interval import IntervalTrigger

        self.scheduler.add_job(
            self._tick,
            trigger=IntervalTrigger(minutes=self._interval),
            id="personalized_search_tick",
            replace_existing=True,
        )
        self.scheduler.start()
        self._running = True
        logger.info("Standalone scheduler started (interval=%dm)", self._interval)

    def stop(self):
        """Stop the scheduler gracefully."""
        if self._running:
            self.scheduler.shutdown(wait=False)
            self._running = False
            logger.info("Standalone scheduler stopped")


async def run_scheduler():
    """Run the scheduler as a standalone async process."""
    from ..config import get_settings
    from ..db import init_models

    settings = get_settings()
    logger.info("Scheduler starting (env=%s)", settings.environment)

    # Initialize database tables (SQLite only; PostgreSQL uses Alembic)
    db_url = os.getenv("DATABASE_URL", "sqlite")
    if "sqlite" in db_url:
        init_models()
        logger.info("SQLite: tables initialized")

    scheduler = StandaloneScheduler()

    # Handle shutdown signals
    def shutdown(signum, frame):
        logger.info("Received signal %d, shutting down...", signum)
        scheduler.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    scheduler.start()

    # Keep the process alive
    logger.info("Scheduler running. Press Ctrl+C to stop.")
    while True:
        await asyncio.sleep(60)


def main():
    """Entry point for the scheduler process."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    )
    asyncio.run(run_scheduler())


if __name__ == "__main__":
    main()
