#!/usr/bin/env python3
"""
Job Search System - Main Entry Point
Usage:
    python -m src.main              # Run daily search
    python -m src.main --dashboard  # Run web dashboard
    python -m src.main --bot        # Run Telegram bot
    python -m src.main --all        # Run dashboard + bot
"""
import asyncio
import sys
from typing import Dict, List

from .config import load_config, load_user_data
from .search.aggregator import JobAggregator
from .matching.scorer import JobScorer
from .matching.deduplicator import deduplicate, filter_applied
from .tracker.database import save_job, get_pending_jobs
from .apply.resume_generator import ResumeGenerator
from .apply.cover_letter import CoverLetterGenerator
from .alerts.telegram import TelegramAlerter


async def run_daily() -> Dict:
    config = load_config()
    user_data = load_user_data()

    print("=" * 60)
    print("Job Search System - Daily Run")
    print("=" * 60)

    # 1. Search
    print("\n[1/7] Searching for jobs...")
    aggregator = JobAggregator(config)
    keywords = config["search"]["keywords"]
    jobs = await aggregator.search_all(keywords)
    print(f"  Total found: {len(jobs)}")

    # 2. Deduplicate
    print("\n[2/7] Deduplicating...")
    jobs = deduplicate(jobs)
    print(f"  After dedup: {len(jobs)}")

    # 3. Filter already applied
    print("\n[3/7] Filtering applied...")
    jobs = filter_applied(jobs)
    print(f"  New jobs: {len(jobs)}")

    # 4. Score
    print("\n[4/7] Scoring jobs...")
    scorer = JobScorer(user_data.get("professional", {}))
    for job in jobs:
        job["match_score"] = scorer.score(job)

    min_score = config["search"]["min_match_score"]
    matched = [j for j in jobs if j["match_score"] >= min_score]
    print(f"  Matched (>= {min_score}%): {len(matched)}")

    # 5. Save to database
    print("\n[5/7] Saving to database...")
    for job in matched:
        save_job(job)

    # 6. Generate resumes and cover letters
    print("\n[6/7] Generating resumes and cover letters...")
    resume_gen = ResumeGenerator()
    cover_gen = CoverLetterGenerator()

    max_apps = config["apply"]["max_applications_per_day"]
    for job in matched[:max_apps]:
        try:
            resume_paths = resume_gen.generate(job)
            cover_path = cover_gen.generate(job)
            job["resume_path"] = resume_paths.get("pdf", "")
            job["cover_letter_path"] = cover_path
            print(f"  Generated: {job.get('company', 'Unknown')}")
        except Exception as e:
            print(f"  Error generating for {job.get('company', 'Unknown')}: {e}")

    # 7. Send Telegram alerts
    print("\n[7/7] Sending notifications...")
    alerter = TelegramAlerter()
    await alerter.send_new_jobs(matched)

    stats = {
        "jobs_found": len(jobs),
        "matched": len(matched),
        "applied": 0,
        "failed": 0,
    }
    await alerter.send_daily_summary(stats)

    print("\n" + "=" * 60)
    print("Daily run complete!")
    print(f"  Jobs found: {stats['jobs_found']}")
    print(f"  Matched: {stats['matched']}")
    print("=" * 60)

    return stats


def run_dashboard():
    from .tracker.dashboard import run_dashboard
    print("Starting dashboard on http://localhost:5000")
    run_dashboard(port=5000, debug=True)


def run_bot():
    from .telegram_bot import JobSearchBot
    print("Starting Telegram bot...")
    bot = JobSearchBot()
    bot.run()


def run_all():
    """Run dashboard and bot together."""
    import threading
    from .tracker.dashboard import run_dashboard
    from .telegram_bot import JobSearchBot

    # Run bot in a separate thread
    bot = JobSearchBot()
    bot_thread = threading.Thread(target=bot.run, daemon=True)
    bot_thread.start()
    print("Telegram bot started in background")

    # Run dashboard in main thread
    print("Starting dashboard on http://localhost:5000")
    run_dashboard(port=5000, debug=False)


def main():
    if "--dashboard" in sys.argv:
        run_dashboard()
    elif "--bot" in sys.argv:
        run_bot()
    elif "--all" in sys.argv:
        run_all()
    elif "--search-only" in sys.argv:
        asyncio.run(run_daily())
    else:
        asyncio.run(run_daily())


if __name__ == "__main__":
    main()
