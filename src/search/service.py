"""Personalized search service — the core agent loop.

Orchestrates a complete per-user search cycle:
    profile → strategy → aggregation → dedup → history filter → score → rank → persist
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import List

from sqlalchemy.orm import Session

from ..logging_config import set_log_context
from ..matching.deduplicator import deduplicate, filter_previously_seen
from ..matching.personalized_scorer import PersonalizedScorer
from ..matching.ranker import rank_jobs
from ..models.candidate import CandidateProfile, CareerPreference
from ..models.search_preferences import SearchPreferences
from ..models.search_run import SearchRun
from ..models.user_job_state import UserJobState
from ..monitoring.metrics import metrics
from ..repositories.job_repo import JobRepository
from .aggregator import JobAggregator
from .strategy import SearchStrategy, build_strategy

logger = logging.getLogger(__name__)


class PersonalizedSearchService:
    """Execute a full personalized search for one user."""

    def __init__(self, session: Session):
        self.session = session
        self.job_repo = JobRepository(session)

    # ── Public API ────────────────────────────────────────────────────

    async def run_for_user(self, user_id: int) -> SearchRun:
        """Run the complete personalized search pipeline for a user."""
        from ..admin.pauses import is_paused_db

        metrics.increment("search.runs.started", tags={"user_id": str(user_id)})
        search_run = SearchRun(
            user_id=user_id,
            started_at=datetime.now(timezone.utc),
            status="running",
        )
        self.session.add(search_run)
        self.session.flush()

        if is_paused_db(self.session, "ingestion"):
            search_run.status = "cancelled"
            search_run.error_message = "paused:ingestion — source ingestion halted by operator"
            search_run.completed_at = datetime.now(timezone.utc)
            self.session.commit()
            logger.warning("Search run %s cancelled: ingestion paused", search_run.id)
            return search_run

        set_log_context(search_run_id=search_run.id, user_id=user_id)

        try:
            # 1. Load profile data
            profile = self.session.query(CandidateProfile).filter_by(user_id=user_id).first()
            if not profile:
                return self._fail(search_run, "Candidate profile not found")

            skills = list(profile.skills or [])
            preferences = self.session.query(CareerPreference).filter_by(candidate_id=profile.id).first()
            search_prefs = self.session.query(SearchPreferences).filter_by(user_id=user_id).first()
            if not search_prefs:
                return self._fail(search_run, "Search preferences not found")

            # 2. Build search strategy
            strategy = build_strategy(profile, skills, preferences, search_prefs)
            logger.info(
                "Strategy for user %d: %d keywords, %d sources",
                user_id,
                len(strategy.keywords),
                len(strategy.sources),
            )
            if not strategy.keywords:
                # Without keywords the aggregator returns nothing; say why instead of a silent 0.
                return self._fail(search_run, "Add a role, skill, or keyword in Search settings before searching")

            # 3. Run aggregator
            source_config = self._build_source_config(strategy)
            aggregator = JobAggregator(source_config)
            jobs = await aggregator.search_all(strategy.keywords)
            health = aggregator.get_health()
            await aggregator.close()

            search_run.sources_attempted = len(health)
            search_run.sources_succeeded = sum(1 for h in health.values() if h.get("status") == "ok")
            search_run.jobs_discovered = len(jobs)
            metrics.histogram("search.jobs.discovered", len(jobs))

            # Source health metrics
            for source_name, source_health in health.items():
                if source_health.get("status") == "ok":
                    metrics.increment("search.source.success", tags={"source": source_name})
                else:
                    metrics.increment("search.source.failure", tags={"source": source_name})

            # 4. Deduplicate
            jobs = deduplicate(jobs)
            search_run.jobs_after_dedup = len(jobs)

            # 5. Filter previously seen
            jobs = filter_previously_seen(user_id, jobs, self.session)
            search_run.jobs_after_history_filter = len(jobs)

            # 6. Score + rank
            scorer = PersonalizedScorer(profile, skills, preferences)
            scored_jobs = []
            for job in jobs:
                try:
                    set_log_context(job_url=job.get("url", ""), source=job.get("source", ""))
                    scored_jobs.append(scorer.score_job(job))
                except Exception as e:
                    logger.warning("Failed to score job %s: %s", job.get("url", ""), e)

            ranked_jobs = rank_jobs(
                scored_jobs,
                preferred_roles=getattr(preferences, "preferred_roles", "") if preferences else "",
                preferred_locations=getattr(preferences, "preferred_locations", "") if preferences else "",
            )

            # 7. Select top N
            max_results = getattr(search_prefs, "max_results_per_search", 10) or 10
            top_jobs = ranked_jobs[:max_results]
            search_run.jobs_matched = len(top_jobs)
            metrics.histogram("search.jobs.matched", len(top_jobs))

            # 8. Persist + create UserJobState
            for job in top_jobs:
                set_log_context(source=job.get("source", ""))
                job_id = self.job_repo.save(job)
                if job_id:
                    self._upsert_user_job_state(user_id, job_id)

            # 9. Complete search run
            search_run.status = "completed"
            search_run.completed_at = datetime.now(timezone.utc)
            search_run.duration_ms = int((search_run.completed_at - search_run.started_at).total_seconds() * 1000)
            metrics.histogram("search.duration_ms", search_run.duration_ms)
            metrics.increment("search.runs.completed")

            # 10. Update schedule
            search_prefs.last_run_at = datetime.now(timezone.utc)
            search_prefs.next_run_at = self._calculate_next_run(search_prefs)

            # 11. Send Telegram digest if connected
            await self._send_telegram_digest(user_id, search_run, top_jobs)

            logger.info(
                "Search complete for user %d: discovered=%d dedup=%d history=%d matched=%d",
                user_id,
                search_run.jobs_discovered,
                search_run.jobs_after_dedup,
                search_run.jobs_after_history_filter,
                search_run.jobs_matched,
            )

            return search_run

        except Exception as e:
            logger.exception("Search failed for user %d", user_id)
            try:
                from ..monitoring.sentry_setup import capture_exception

                capture_exception(e, {"user_id": user_id, "search_run_id": search_run.id})
            except Exception:
                pass
            return self._fail(search_run, str(e))

    def get_due_users(self) -> List[int]:
        """Return user_ids whose scheduled search is due."""
        now = datetime.now(timezone.utc)
        prefs_list = (
            self.session.query(SearchPreferences)
            .filter(SearchPreferences.frequency.in_(["daily", "every_2_days"]))
            .all()
        )

        due = []
        for p in prefs_list:
            if p.next_run_at is None or p.next_run_at <= now:
                due.append(p.user_id)
        return due

    # ── Private helpers ───────────────────────────────────────────────

    def _fail(self, search_run: SearchRun, message: str) -> SearchRun:
        search_run.status = "failed"
        search_run.error_message = message
        search_run.completed_at = datetime.now(timezone.utc)
        metrics.increment("search.runs.failed")
        return search_run

    def _build_source_config(self, strategy: SearchStrategy) -> dict:
        """Build the config dict that JobAggregator.__init__ expects."""
        config = {"search": {"remote": {}, "bangladesh": {}}}
        remote_keys = {
            "RemoteOKScraper": "remoteok",
            "RemotiveScraper": "remotive",
            "YCWASScraper": "yc_was",
            "WellfoundScraper": "wellfound",
            "StartupJobsScraper": "startup_jobs",
        }
        bd_keys = {
            "LinkedInBDScraper": "linkedin",
            "FacebookGroupsScraper": "facebook_groups",
            "BDTechJobsScraper": "bdtechjobs",
        }
        for source in strategy.sources:
            if source in remote_keys:
                config["search"]["remote"][remote_keys[source]] = True
            elif source in bd_keys:
                config["search"]["bangladesh"][bd_keys[source]] = True

        # If no sources configured, use all (fallback)
        if not any(config["search"]["remote"].values()) and not any(config["search"]["bangladesh"].values()):
            for key in remote_keys.values():
                config["search"]["remote"][key] = True
            for key in bd_keys.values():
                config["search"]["bangladesh"][key] = True

        return config

    def _upsert_user_job_state(self, user_id: int, job_id: int):
        """Create or update the user-job relationship record."""
        state = self.session.query(UserJobState).filter_by(user_id=user_id, job_id=job_id).first()
        if state:
            state.last_seen_at = datetime.now(timezone.utc)
            state.times_seen += 1
        else:
            state = UserJobState(
                user_id=user_id,
                job_id=job_id,
                first_seen_at=datetime.now(timezone.utc),
                last_seen_at=datetime.now(timezone.utc),
                times_seen=1,
            )
            self.session.add(state)

    def _calculate_next_run(self, prefs: SearchPreferences) -> datetime:
        """Calculate the next run time in UTC based on user timezone."""
        try:
            from zoneinfo import ZoneInfo

            tz = ZoneInfo(prefs.timezone or "UTC")
        except Exception:
            tz = None

        now_utc = datetime.now(timezone.utc)

        if tz:
            now_local = now_utc.replace(tzinfo=ZoneInfo("UTC")).astimezone(tz)
            target_local = now_local.replace(
                hour=prefs.preferred_hour or 9,
                minute=0,
                second=0,
                microsecond=0,
            )
            if target_local <= now_local:
                target_local += timedelta(days=1)
            if prefs.frequency == "every_2_days":
                target_local += timedelta(days=1)
            return target_local.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)
        else:
            # No timezone info — schedule for tomorrow at the preferred hour
            target = now_utc.replace(
                hour=prefs.preferred_hour or 9,
                minute=0,
                second=0,
                microsecond=0,
            ) + timedelta(days=1)
            if prefs.frequency == "every_2_days":
                target += timedelta(days=1)
            return target

    async def _send_telegram_digest(self, user_id: int, search_run: SearchRun, ranked_jobs: List[dict]):
        """Send personalized Telegram digest if user is connected."""
        try:
            from ..alerts.personalized_digest import PersonalizedDigest
            from ..alerts.telegram import TelegramAlerter
            from ..models.user_telegram import UserTelegramConfig

            telegram_config = (
                self.session.query(UserTelegramConfig)
                .filter_by(user_id=user_id, connected=True, notifications_enabled=True)
                .first()
            )

            if not telegram_config:
                logger.info("User %d has no Telegram connection, skipping digest", user_id)
                return

            if not ranked_jobs:
                logger.info("No jobs to send for user %d, skipping digest", user_id)
                return

            # Build digest
            profile = self.session.query(CandidateProfile).filter_by(user_id=user_id).first()
            profile_name = ""
            if profile:
                profile_name = getattr(profile, "name", "") or ""

            digest = PersonalizedDigest()
            message = digest.build(search_run, ranked_jobs, profile_name)

            # Send
            alerter = TelegramAlerter()
            sent = await alerter.send_digest(telegram_config.chat_id, message)

            if sent:
                search_run.jobs_notified = len(ranked_jobs)
                metrics.increment("search.notifications.sent")
                logger.info(
                    "Telegram digest sent to user %d (chat_id=%s), %d jobs",
                    user_id,
                    telegram_config.chat_id,
                    len(ranked_jobs),
                )
            else:
                metrics.increment("search.notifications.failed")
                logger.warning("Failed to send Telegram digest to user %d", user_id)

        except Exception as e:
            metrics.increment("search.notifications.failed")
            logger.error("Error sending Telegram digest to user %d: %s", user_id, e)
