#!/usr/bin/env python3
"""
Job Search System — Main Entry Point

Orchestrates the full pipeline:
  Search → Dedup → Score → Explain → Prioritize → Save
  → Career Intelligence → Generate Documents → Quality Check
  → Application State Machine → Contact Discovery → Notify

Usage:
    python -m src.main              # Run daily search for all due users
    python -m src.main --user 1     # Run search for user 1
    python -m src.main --bot        # Run Telegram bot
"""

import asyncio
import logging
import os
import sys
from typing import Dict
from urllib.parse import urlparse

from .db import create_session, init_models
from .logging_config import get_logger

logger = get_logger("careeros.main")


def _is_sqlite_url(url: str) -> bool:
    try:
        return (urlparse(url).scheme or "").lower().startswith("sqlite")
    except Exception:
        return "sqlite" in (url or "").lower()


async def run_daily() -> Dict:
    """Run personalized search for all due users."""
    logger.info("Job Search System — Personalized Daily Run")
    failed = 0

    if _is_sqlite_url(os.getenv("DATABASE_URL", "sqlite")):
        init_models()
    session = create_session()
    try:
        from .search.service import PersonalizedSearchService

        service = PersonalizedSearchService(session)

        due_users = service.get_due_users()
        if not due_users:
            logger.info("No users due for search.")
            return {"jobs_found": 0, "matched": 0, "users_searched": 0}

        total_discovered = 0
        total_matched = 0

        for user_id in due_users:
            logger.info("Running search for user %s", user_id)
            try:
                search_run = await service.run_for_user(user_id)
                session.commit()
            except Exception:
                logger.exception("Daily run failed for user %s", user_id)
                try:
                    session.rollback()
                except Exception:
                    pass
                failed += 1
                continue

            total_discovered += search_run.jobs_discovered  # type: ignore[assignment]
            total_matched += search_run.jobs_matched  # type: ignore[assignment]

            logger.info(
                "User %s done status=%s discovered=%s matched=%s duration=%sms",
                user_id,
                search_run.status,
                search_run.jobs_discovered,
                search_run.jobs_matched,
                search_run.duration_ms,
            )
            if getattr(search_run, "status", "") == "failed":
                failed += 1

        stats = {
            "jobs_found": total_discovered,
            "matched": total_matched,
            "users_searched": len(due_users),
            "failed": failed,
        }

        logger.info(
            "Daily run complete users=%s discovered=%s matched=%s failed=%s",
            stats["users_searched"],
            stats["jobs_found"],
            stats["matched"],
            failed,
        )

        return stats
    finally:
        session.close()


def run_bot():
    from .telegram_bot import JobSearchBot

    print("Starting Telegram bot...")
    bot = JobSearchBot()
    bot.run()


async def run_single_user(user_id: int):
    """Run personalized search for a single user."""
    logger.info("Job Search System — Run for User %s", user_id)

    if _is_sqlite_url(os.getenv("DATABASE_URL", "sqlite")):
        init_models()
    session = create_session()
    try:
        from .search.service import PersonalizedSearchService

        service = PersonalizedSearchService(session)

        try:
            search_run = await service.run_for_user(user_id)
            session.commit()
        except Exception:
            logger.exception("Single-user run failed for user %s", user_id)
            try:
                session.rollback()
            except Exception:
                pass
            sys.exit(1)

        logger.info(
            "User %s done status=%s discovered=%s matched=%s",
            user_id,
            search_run.status,
            search_run.jobs_discovered,
            search_run.jobs_matched,
        )

        if search_run.status == "failed":
            logger.error("Run failed: %s", search_run.error_message)
            sys.exit(1)
    finally:
        session.close()


def main():
    if "--bot" in sys.argv:
        run_bot()
    elif "--user" in sys.argv:
        idx = sys.argv.index("--user")
        if idx + 1 < len(sys.argv):
            try:
                user_id = int(sys.argv[idx + 1])
            except ValueError:
                logger.error("Invalid --user value: %r (must be int)", sys.argv[idx + 1])
                print("Usage: python -m src.main --user <user_id>")
                sys.exit(2)
            asyncio.run(run_single_user(user_id))
        else:
            print("Usage: python -m src.main --user <user_id>")
            sys.exit(1)
    else:
        stats = asyncio.run(run_daily())
        if stats.get("failed"):
            sys.exit(1)


if __name__ == "__main__":
    main()
