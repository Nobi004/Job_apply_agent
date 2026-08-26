#!/usr/bin/env python3
"""
Job Search System — Main Entry Point

Orchestrates the full pipeline:
  Search → Dedup → Score → Explain → Prioritize → Save
  → Career Intelligence → Generate Documents → Quality Check
  → Application State Machine → Contact Discovery → Notify

Usage:
    python -m src.main              # Run daily search
    python -m src.main --dashboard  # Run web dashboard
    python -m src.main --bot        # Run Telegram bot
    python -m src.main --all        # Run dashboard + bot
"""
import asyncio
import sys
from datetime import datetime
from typing import Dict

from .config import load_config, load_user_data, USER_DATA_PATH
from .search.aggregator import JobAggregator
from .matching.fit_scorer import JobFitScorer
from .matching.explainer import JobExplainer
from .matching.priority import ApplicationPriorityCalculator
from .matching.deduplicator import deduplicate, filter_applied
from .apply.resume_generator import ResumeGenerator
from .apply.cover_letter import CoverLetterGenerator
from .apply.quality import ApplicationQualityScorer
from .apply.approval_queue import ApprovalQueue
from .alerts.telegram import TelegramAlerter

from .db import create_session, init_models
from .candidate.evidence_store import EvidenceStore
from .repositories.job_repo import JobRepository
from .repositories.application_repo import ApplicationRepository
from .models.application import ApplicationStatus


def _load_candidate_profile(user_data: dict) -> tuple:
    """Build candidate profile dict and skill list from user_data.json."""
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
        "remote_only": True,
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

    # Initialize DB models
    init_models()

    session = create_session()
    try:
        _migrate_evidence_if_needed(session, user_data)

        job_repo = JobRepository(session)
        app_repo = ApplicationRepository(session)

        # Build candidate profile for scoring
        candidate_profile, candidate_skills = _load_candidate_profile(user_data)

        # Initialize intelligence modules
        fit_scorer = JobFitScorer(candidate_profile, candidate_skills)
        explainer = JobExplainer()
        priority_calc = ApplicationPriorityCalculator()
        quality_scorer = ApplicationQualityScorer()
        approval_queue = ApprovalQueue()

        # 1. Search
        print("\n[1/12] Searching for jobs...")
        aggregator = JobAggregator(config)
        keywords = config["search"]["keywords"]
        jobs = await aggregator.search_all(keywords)
        print(f"  Total found: {len(jobs)}")

        # 2. Deduplicate
        print("\n[2/12] Deduplicating...")
        jobs = deduplicate(jobs)
        print(f"  After dedup: {len(jobs)}")

        # 3. Filter already applied
        print("\n[3/12] Filtering applied...")
        jobs = filter_applied(jobs)
        print(f"  New jobs: {len(jobs)}")

        # 4. Score with JobFitScorer
        print("\n[4/12] Scoring jobs (10-factor fit analysis)...")
        for job in jobs:
            fit = fit_scorer.score(job)
            job["fit_breakdown"] = fit.to_dict()
            job["match_score"] = fit.total

        min_score = config["search"]["min_match_score"]
        matched = [j for j in jobs if j["match_score"] >= min_score]
        print(f"  Matched (>= {min_score}%): {len(matched)}")

        # 5. Prioritize and explain
        print("\n[5/12] Prioritizing and explaining...")
        for job in matched:
            fit_data = job["fit_breakdown"]
            from .matching.fit_scorer import FitBreakdown
            fit = FitBreakdown(**{
                k: v for k, v in fit_data.items()
                if k not in ("strengths", "risks")
            })
            fit.strengths = fit_data.get("strengths", [])
            fit.risks = fit_data.get("risks", [])

            job["explanation"] = explainer.explain(job, fit)
            job["explanation_short"] = explainer.explain_short(job, fit)

            pref = user_data.get("work_authorization", {})
            priority = priority_calc.calculate(fit, job, preferences={
                "requires_sponsorship": pref.get("requires_sponsorship", True),
                "remote_only": True,
            })
            job["priority"] = priority.to_dict()

        matched.sort(key=lambda j: j["priority"]["final_priority"], reverse=True)

        for job in matched[:5]:
            tier = job["priority"]["tier"]
            print(f"  [{tier.upper():>10}] {job['explanation_short']}")

        # 6. Career Intelligence (interview probability + re-ranking)
        print("\n[6/12] Career intelligence analysis...")
        try:
            from .career.interview_probability import InterviewProbabilityPredictor
            predictor = InterviewProbabilityPredictor(session)
            for job in matched:
                try:
                    prediction = predictor.predict(job)
                    job["interview_probability"] = prediction.probability
                except Exception:
                    job["interview_probability"] = 0.5
            print(f"  Interview probability computed for {len(matched)} jobs")
        except Exception as e:
            print(f"  Career intelligence skipped: {e}")

        # 7. Save to database + create Application records
        print("\n[7/12] Saving to database...")
        for job in matched:
            job_id = job_repo.save(job)
            if job_id:
                job["id"] = job_id
                # Create Application record
                existing_app = app_repo.get_by_job_id(job_id)
                if not existing_app:
                    app = app_repo.create(
                        job_id=job_id,
                        status=ApplicationStatus.QUALIFIED,
                        notes=job.get("explanation_short", ""),
                    )
                    job["application_id"] = app.id

        # 8. Generate resumes and cover letters
        print("\n[8/12] Generating documents...")
        resume_gen = ResumeGenerator()
        cover_gen = CoverLetterGenerator()

        max_apps = config["apply"]["max_applications_per_day"]
        for job in matched[:max_apps]:
            try:
                resume_paths = resume_gen.generate(job)
                cover_path = cover_gen.generate(job)
                job["resume_path"] = resume_paths.get("pdf", "")
                job["cover_letter_path"] = cover_path

                # Update application with document paths
                app_id = job.get("application_id")
                if app_id:
                    app = app_repo.get_by_id(app_id)
                    if app:
                        app.resume_path = job["resume_path"]
                        app.cover_letter_path = job["cover_letter_path"]
                        session.flush()

                print(f"  Generated: {job.get('company', 'Unknown')}")
            except Exception as e:
                print(f"  Error generating for {job.get('company', 'Unknown')}: {e}")

        # 9. Quality check and approval queue
        print("\n[9/12] Quality checking and queuing...")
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

            # Update application with quality score
            app_id = job.get("application_id")
            if app_id:
                app = app_repo.get_by_id(app_id)
                if app:
                    app.quality_score = quality.overall_score
                    app_repo.transition(
                        app_id,
                        ApplicationStatus.PREPARED,
                        trigger="agent_action",
                        details=f"Quality score: {quality.overall_score}",
                    )
                    session.flush()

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

        # 10. Contact discovery from job descriptions
        print("\n[10/12] Discovering contacts...")
        try:
            from .networking.discovery import ContactDiscovery
            from .networking.crm import NetworkingCRM

            discovery = ContactDiscovery()
            crm = NetworkingCRM(session)
            contacts_found = 0

            for job in matched[:max_apps]:
                desc = job.get("description", "")
                company = job.get("company", "")
                if desc and company:
                    contacts = discovery.discover_from_job_description(desc, company)
                    for c in contacts:
                        if c.email or c.linkedin_url:
                            crm.add_contact(
                                name=c.name or "Unknown",
                                role=c.role or "",
                                company_name=company,
                                email=c.email or "",
                                linkedin_url=c.linkedin_url or "",
                                notes=f"Auto-discovered from {job.get('title', 'job posting')}",
                                discovery_source="pipeline",
                            )
                            contacts_found += 1
            print(f"  Discovered {contacts_found} contacts")
        except Exception as e:
            print(f"  Contact discovery skipped: {e}")

        # 11. Career strategy (weekly)
        print("\n[11/12] Career strategy...")
        try:
            from .career.strategy import CareerStrategyAgent
            strategy = CareerStrategyAgent(session)

            # Check if it's Monday (weekly strategy day)
            if datetime.utcnow().weekday() == 0:
                insights = strategy.generate_weekly_insights()
                print(f"  Generated {len(insights.get('insights', []))} strategic insights")
            else:
                print("  Skipping (not Monday)")
        except Exception as e:
            print(f"  Career strategy skipped: {e}")

        # 12. Send Telegram alerts
        print("\n[12/12] Sending notifications...")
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

    finally:
        session.close()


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
