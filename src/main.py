#!/usr/bin/env python3
"""
Job Search System — Main Entry Point

Orchestrates the full pipeline:
  Search → Dedup → Score (JobFitScorer) → Explain → Prioritize
  → Generate Documents → Quality Check → Approval Queue → Notify

Usage:
    python -m src.main              # Run daily search
    python -m src.main --dashboard  # Run web dashboard
    python -m src.main --bot        # Run Telegram bot
    python -m src.main --all        # Run dashboard + bot
"""
import asyncio
import sys
from typing import Dict

from .config import load_config, load_user_data, USER_DATA_PATH
from .search.aggregator import JobAggregator
from .matching.fit_scorer import JobFitScorer
from .matching.explainer import JobExplainer
from .matching.priority import ApplicationPriorityCalculator
from .matching.deduplicator import deduplicate, filter_applied
from .tracker.database import save_job
from .apply.resume_generator import ResumeGenerator
from .apply.cover_letter import CoverLetterGenerator
from .apply.quality import ApplicationQualityScorer
from .apply.approval_queue import ApprovalQueue
from .alerts.telegram import TelegramAlerter

from .db import create_session, init_models
from .candidate.evidence_store import EvidenceStore


def _load_candidate_profile(user_data: dict) -> tuple:
    """Build candidate profile dict and skill list from user_data.json.

    Returns:
        (profile_dict, skill_list) for JobFitScorer
    """
    prof = user_data.get("professional", {})
    work_auth = user_data.get("work_authorization", {})
    personal = user_data.get("personal_info", {})

    profile = {
        "title": prof.get("current_title", ""),
        "years_experience": prof.get("years_of_experience", "0"),
        "requires_sponsorship": work_auth.get("requires_sponsorship", True),
        "authorized_to_work": work_auth.get("authorized_to_work", False),
        "willing_to_relocate": work_auth.get("willing_to_relocate", True),
        "location": personal.get("location", ""),
        "remote_only": True,  # default preference
    }

    skills = prof.get("skills", [])
    return profile, skills


def _migrate_evidence_if_needed(session, user_data: dict) -> None:
    """Auto-migrate user_data.json to EvidenceStore if no profile exists."""
    email = user_data.get("personal_info", {}).get("email", "")
    if not email:
        return

    store = EvidenceStore(session)
    existing = store.get_profile(email)
    if not existing:
        print("  Migrating user_data.json to EvidenceStore...")
        store.migrate_from_user_data(str(USER_DATA_PATH))
        print("  Migration complete.")


async def run_daily() -> Dict:
    config = load_config()
    user_data = load_user_data()

    print("=" * 60)
    print("Job Search System — Daily Run")
    print("=" * 60)

    # Initialize new DB models
    init_models()

    # Create session for EvidenceStore
    session = create_session()
    try:
        _migrate_evidence_if_needed(session, user_data)
    finally:
        session.close()

    # Build candidate profile for scoring
    candidate_profile, candidate_skills = _load_candidate_profile(user_data)

    # Initialize intelligence modules
    fit_scorer = JobFitScorer(candidate_profile, candidate_skills)
    explainer = JobExplainer()
    priority_calc = ApplicationPriorityCalculator()
    quality_scorer = ApplicationQualityScorer()
    approval_queue = ApprovalQueue()

    # 1. Search
    print("\n[1/9] Searching for jobs...")
    aggregator = JobAggregator(config)
    keywords = config["search"]["keywords"]
    jobs = await aggregator.search_all(keywords)
    print(f"  Total found: {len(jobs)}")

    # 2. Deduplicate
    print("\n[2/9] Deduplicating...")
    jobs = deduplicate(jobs)
    print(f"  After dedup: {len(jobs)}")

    # 3. Filter already applied
    print("\n[3/9] Filtering applied...")
    jobs = filter_applied(jobs)
    print(f"  New jobs: {len(jobs)}")

    # 4. Score with JobFitScorer (10-factor weighted scoring)
    print("\n[4/9] Scoring jobs (10-factor fit analysis)...")
    for job in jobs:
        fit = fit_scorer.score(job)
        job["fit_breakdown"] = fit.to_dict()
        job["match_score"] = fit.total

    min_score = config["search"]["min_match_score"]
    matched = [j for j in jobs if j["match_score"] >= min_score]
    print(f"  Matched (>= {min_score}%): {len(matched)}")

    # 5. Prioritize and explain
    print("\n[5/9] Prioritizing and explaining...")
    for job in matched:
        fit_data = job["fit_breakdown"]
        from .matching.fit_scorer import FitBreakdown
        fit = FitBreakdown(**{
            k: v for k, v in fit_data.items()
            if k not in ("strengths", "risks")
        })
        fit.strengths = fit_data.get("strengths", [])
        fit.risks = fit_data.get("risks", [])

        # Generate explanation
        job["explanation"] = explainer.explain(job, fit)
        job["explanation_short"] = explainer.explain_short(job, fit)

        # Calculate priority
        pref = user_data.get("work_authorization", {})
        priority = priority_calc.calculate(fit, job, preferences={
            "requires_sponsorship": pref.get("requires_sponsorship", True),
            "remote_only": True,
        })
        job["priority"] = priority.to_dict()

    # Sort by priority
    matched.sort(key=lambda j: j["priority"]["final_priority"], reverse=True)

    # Show top recommendations
    for job in matched[:5]:
        tier = job["priority"]["tier"]
        print(f"  [{tier.upper():>10}] {job['explanation_short']}")

    # 6. Save to database
    print("\n[6/9] Saving to database...")
    for job in matched:
        save_job(job)

    # 7. Generate resumes and cover letters
    print("\n[7/9] Generating documents...")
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

    # 8. Quality check and approval queue
    print("\n[8/9] Quality checking and queuing...")
    for job in matched[:max_apps]:
        resume_text = ""
        cover_text = ""
        try:
            if job.get("resume_path"):
                with open(job["resume_path"], encoding="utf-8", errors="ignore") as f:
                    resume_text = f.read()
            if job.get("cover_letter_path"):
                with open(job["cover_letter_path"], encoding="utf-8", errors="ignore") as f:
                    cover_text = f.read()
        except Exception:
            pass

        quality = quality_scorer.score(
            job=job,
            resume_text=resume_text,
            cover_letter_text=cover_text,
            candidate_skills=candidate_skills,
        )
        job["quality_score"] = quality.to_dict()

        # Add to approval queue
        if resume_text:
            approval_queue.add_document(
                doc_type="resume",
                job_title=job.get("title", ""),
                company=job.get("company", ""),
                content=resume_text,
                job_url=job.get("url"),
                quality_score=quality.overall_score,
            )
        if cover_text:
            approval_queue.add_document(
                doc_type="cover_letter",
                job_title=job.get("title", ""),
                company=job.get("company", ""),
                content=cover_text,
                job_url=job.get("url"),
                quality_score=quality.overall_score,
            )

    queue_stats = approval_queue.get_stats()
    print(f"  Queued: {queue_stats['pending']} documents pending review")

    # 9. Send Telegram alerts
    print("\n[9/9] Sending notifications...")
    alerter = TelegramAlerter()
    await alerter.send_new_jobs(matched)

    stats = {
        "jobs_found": len(jobs),
        "matched": len(matched),
        "queued_for_review": queue_stats["pending"],
        "top_tier": sum(
            1 for j in matched
            if j.get("priority", {}).get("tier") in ("exceptional", "strong")
        ),
    }
    await alerter.send_daily_summary(stats)

    print("\n" + "=" * 60)
    print("Daily run complete!")
    print(f"  Jobs found: {stats['jobs_found']}")
    print(f"  Matched: {stats['matched']}")
    print(f"  Top tier: {stats['top_tier']}")
    print(f"  Queued for review: {stats['queued_for_review']}")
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

    bot = JobSearchBot()
    bot_thread = threading.Thread(target=bot.run, daemon=True)
    bot_thread.start()
    print("Telegram bot started in background")

    print("Starting dashboard on http://localhost:5000")
    run_dashboard(port=5000, debug=False)


def main():
    if "--dashboard" in sys.argv:
        run_dashboard()
    elif "--bot" in sys.argv:
        run_bot()
    elif "--all" in sys.argv:
        run_all()
    else:
        asyncio.run(run_daily())


if __name__ == "__main__":
    main()
