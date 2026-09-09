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
import os
import sys
from typing import Dict

from .db import create_session, init_models


async def run_daily() -> Dict:
    """Run personalized search for all due users."""
    print("=" * 60)
    print("Job Search System — Personalized Daily Run")
    print("=" * 60)

    if "sqlite" in os.getenv("DATABASE_URL", "sqlite"):
        init_models()
    session = create_session()
    try:
        from .search.service import PersonalizedSearchService

        service = PersonalizedSearchService(session)

        due_users = service.get_due_users()
        if not due_users:
            print("No users due for search.")
            return {"jobs_found": 0, "matched": 0, "users_searched": 0}

        total_discovered = 0
        total_matched = 0

        for user_id in due_users:
            print(f"\n--- User {user_id} ---")
            search_run = await service.run_for_user(user_id)
            session.commit()

            total_discovered += search_run.jobs_discovered  # type: ignore[assignment]
            total_matched += search_run.jobs_matched  # type: ignore[assignment]

            print(f"  Status: {search_run.status}")
            print(f"  Discovered: {search_run.jobs_discovered}")
            print(f"  After dedup: {search_run.jobs_after_dedup}")
            print(f"  After history: {search_run.jobs_after_history_filter}")
            print(f"  Matched: {search_run.jobs_matched}")
            print(f"  Duration: {search_run.duration_ms}ms")

        stats = {
            "jobs_found": total_discovered,
            "matched": total_matched,
            "users_searched": len(due_users),
        }

        print("\n" + "=" * 60)
        print("Daily run complete!")
        print(f"  Users searched: {stats['users_searched']}")
        print(f"  Total discovered: {stats['jobs_found']}")
        print(f"  Total matched: {stats['matched']}")
        print("=" * 60)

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
    print("=" * 60)
    print(f"Job Search System — Run for User {user_id}")
    print("=" * 60)

    if "sqlite" in os.getenv("DATABASE_URL", "sqlite"):
        init_models()
    session = create_session()
    try:
        from .search.service import PersonalizedSearchService

        service = PersonalizedSearchService(session)

        search_run = await service.run_for_user(user_id)
        session.commit()

        print(f"\n  Status: {search_run.status}")
        print(f"  Discovered: {search_run.jobs_discovered}")
        print(f"  After dedup: {search_run.jobs_after_dedup}")
        print(f"  After history: {search_run.jobs_after_history_filter}")
        print(f"  Matched: {search_run.jobs_matched}")
        print(f"  Duration: {search_run.duration_ms}ms")

        if search_run.status == "failed":
            print(f"\n  Error: {search_run.error_message}")
            sys.exit(1)
    finally:
        session.close()


def main():
    if "--bot" in sys.argv:
        run_bot()
    elif "--user" in sys.argv:
        idx = sys.argv.index("--user")
        if idx + 1 < len(sys.argv):
            user_id = int(sys.argv[idx + 1])
            asyncio.run(run_single_user(user_id))
        else:
            print("Usage: python -m src.main --user <user_id>")
            sys.exit(1)
    else:
        asyncio.run(run_daily())


if __name__ == "__main__":
    main()
