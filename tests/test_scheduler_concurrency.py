"""B2: Scheduler concurrency and tick flow tests.

Tests that the scheduler correctly finds due users and runs searches.
"""
import os
import pytest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch, MagicMock

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")

from src.db import get_engine, create_session
from src.models.base import Base
from src.models.user import User, Subscription
from src.models.candidate import CandidateProfile
from src.models.search_preferences import SearchPreferences
from src.models.search_run import SearchRun
from src.auth import hash_password


@pytest.fixture(autouse=True)
def fresh_db():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


def _create_user(user_id_offset=0):
    db = create_session()
    user = User(
        email=f"sched{user_id_offset}@example.com",
        username=f"scheduser{user_id_offset}",
        hashed_password=hash_password("test123"),
        full_name=f"Scheduler Test {user_id_offset}",
        is_active=True,
    )
    db.add(user)
    db.flush()

    profile = CandidateProfile(user_id=user.id, name=f"User {user_id_offset}", email=f"sched{user_id_offset}@example.com")
    db.add(profile)

    sub = Subscription(user_id=user.id, plan="free", max_applications_per_month=100)
    db.add(sub)
    db.commit()
    uid = user.id
    db.close()
    return uid


class TestPersonalizedScheduler:
    def test_tick_finds_due_users(self):
        uid = _create_user(1)

        db = create_session()
        prefs = SearchPreferences(
            user_id=uid,
            frequency="daily",
            preferred_hour=9,
            timezone="UTC",
            keywords="python",
            sources="remote",
            next_run_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )
        db.add(prefs)
        db.commit()
        db.close()

        from src.scheduler.personalized_scheduler import PersonalizedScheduler
        sched = PersonalizedScheduler(create_session)

        mock_service = MagicMock()
        mock_service.get_due_users.return_value = [uid]
        mock_service.run_for_user = AsyncMock(return_value=MagicMock(status="completed", jobs_matched=0))

        with patch("src.search.service.PersonalizedSearchService", return_value=mock_service):
            import asyncio
            asyncio.run(sched._tick())

        mock_service.run_for_user.assert_called_once_with(uid)

    def test_tick_skips_when_no_due_users(self):
        uid = _create_user(2)

        db = create_session()
        prefs = SearchPreferences(
            user_id=uid,
            frequency="daily",
            preferred_hour=9,
            timezone="UTC",
            keywords="python",
            sources="remote",
            next_run_at=datetime.now(timezone.utc) + timedelta(hours=12),
        )
        db.add(prefs)
        db.commit()
        db.close()

        from src.scheduler.personalized_scheduler import PersonalizedScheduler
        sched = PersonalizedScheduler(create_session)

        mock_service = MagicMock()
        mock_service.get_due_users.return_value = []
        mock_service.run_for_user = AsyncMock()

        with patch("src.search.service.PersonalizedSearchService", return_value=mock_service):
            import asyncio
            asyncio.run(sched._tick())

        mock_service.run_for_user.assert_not_called()

    def test_tick_handles_search_failure(self):
        uid = _create_user(3)

        db = create_session()
        prefs = SearchPreferences(
            user_id=uid,
            frequency="daily",
            preferred_hour=9,
            timezone="UTC",
            keywords="python",
            sources="remote",
            next_run_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )
        db.add(prefs)
        db.commit()
        db.close()

        from src.scheduler.personalized_scheduler import PersonalizedScheduler
        sched = PersonalizedScheduler(create_session)

        mock_service = MagicMock()
        mock_service.get_due_users.return_value = [uid]
        mock_service.run_for_user = AsyncMock(side_effect=RuntimeError("Search failed"))

        with patch("src.search.service.PersonalizedSearchService", return_value=mock_service):
            import asyncio
            asyncio.run(sched._tick())

        mock_service.run_for_user.assert_called_once()

    def test_multiple_users_processed(self):
        uids = [_create_user(10 + i) for i in range(3)]

        db = create_session()
        for uid in uids:
            prefs = SearchPreferences(
                user_id=uid,
                frequency="daily",
                preferred_hour=9,
                timezone="UTC",
                keywords="python",
                sources="remote",
                next_run_at=datetime.now(timezone.utc) - timedelta(hours=1),
            )
            db.add(prefs)
        db.commit()
        db.close()

        from src.scheduler.personalized_scheduler import PersonalizedScheduler
        sched = PersonalizedScheduler(create_session)

        mock_service = MagicMock()
        mock_service.get_due_users.return_value = uids
        mock_service.run_for_user = AsyncMock(return_value=MagicMock(status="completed", jobs_matched=0))

        with patch("src.search.service.PersonalizedSearchService", return_value=mock_service):
            import asyncio
            asyncio.run(sched._tick())

        assert mock_service.run_for_user.call_count == 3

    def test_double_start_prevented(self):
        from src.scheduler.personalized_scheduler import PersonalizedScheduler
        sched = PersonalizedScheduler(create_session)

        sched._running = True
        sched.start(interval_minutes=1)
        assert sched._running is True


class _NoopAggregator:
    """Offline stand-in for JobAggregator: zero jobs, healthy, no network."""

    def __init__(self, *args, **kwargs):
        pass

    async def search_all(self, keywords):
        return []

    def get_health(self):
        return {}

    async def close(self):
        return None


def _create_due_user(offset):
    """Create a user with SearchPreferences due right now. Returns user id."""
    uid = _create_user(offset)
    db = create_session()
    prefs = SearchPreferences(
        user_id=uid,
        frequency="daily",
        preferred_hour=9,
        timezone="UTC",
        keywords="python",
        sources="remote",
        next_run_at=datetime.now(timezone.utc) - timedelta(hours=1),
    )
    db.add(prefs)
    db.commit()
    db.close()
    return uid


# Shared counter for the coroutine-fn wrappers below (plain dict avoids
# cross-test MagicMock bookkeeping; reset at the start of each test).
probe_calls = {"count": 0}


class TestRestartIdempotencyProbe:
    """REL-008 probe: prove (or disprove) duplicate processing.

    Live PG has zero due users and must not be mutated, so the mechanism
    is proven deterministically here on a throwaway DB with the same code
    path (service.run_for_user / scheduler._tick).
    """

    def test_double_run_for_user_creates_duplicate_runs(self):
        """Idempotency probe: invoking the run path twice duplicates runs.

        run_for_user() unconditionally inserts a new SearchRun row — there
        is no (user, period) idempotency guard. Second call must create
        zero new rows to pass; it currently creates one (proves gap).
        """
        from src.search.service import PersonalizedSearchService

        uid = _create_due_user(100)

        with patch("src.search.service.JobAggregator", _NoopAggregator):
            db = create_session()
            service = PersonalizedSearchService(db)
            import asyncio

            asyncio.run(service.run_for_user(uid))
            db.commit()
            asyncio.run(service.run_for_user(uid))
            db.commit()
            runs = db.query(SearchRun).filter_by(user_id=uid).all()
            db.close()

        # PROBE EVIDENCE: 2 rows for one user/period => no idempotency guard.
        assert len(runs) == 2

    def test_concurrent_ticks_both_process_same_due_user(self):
        """Two-instance probe (deterministic): concurrent ticks duplicate work.

        Two ticks with independent sessions (as two scheduler containers
        would have) both observe the user as due — get_due_users() claims
        nothing — so both run the search.
        """
        from src.scheduler.personalized_scheduler import PersonalizedScheduler

        uid = _create_due_user(101)
        probe_calls["count"] = 0

        mock_service = MagicMock()
        mock_service.get_due_users.return_value = [uid]

        async def slow_run(user_id):
            import asyncio as _asyncio

            probe_calls["count"] += 1
            await _asyncio.sleep(0.2)
            return MagicMock(status="completed", jobs_matched=0)

        mock_service.run_for_user = slow_run

        async def run_two_ticks():
            import asyncio as _asyncio

            sched_a = PersonalizedScheduler(create_session)
            sched_b = PersonalizedScheduler(create_session)
            with patch(
                "src.search.service.PersonalizedSearchService",
                return_value=mock_service,
            ):
                await _asyncio.gather(sched_a._tick(), sched_b._tick())

        import asyncio

        asyncio.run(run_two_ticks())

        # PROBE EVIDENCE: both ticks processed the same user => no claim/lock.
        assert probe_calls["count"] == 2


class TestWorkerSchedulerOverlapGuard:
    """StandaloneScheduler (src/worker/scheduler.py) overlap hardening."""

    def test_overlapping_ticks_second_is_skipped(self):
        from src.worker.scheduler import StandaloneScheduler

        uid = _create_due_user(102)
        probe_calls["count"] = 0

        async def slow_run(user_id):
            import asyncio as _asyncio

            probe_calls["count"] += 1
            await _asyncio.sleep(0.3)
            return MagicMock(status="completed", jobs_matched=0)

        mock_service = MagicMock()
        mock_service.get_due_users.return_value = [uid]
        mock_service.run_for_user = slow_run

        async def run_two_ticks():
            import asyncio as _asyncio

            sched = StandaloneScheduler()
            with patch(
                "src.search.service.PersonalizedSearchService",
                return_value=mock_service,
            ):
                await _asyncio.gather(sched._tick(), sched._tick())

        import asyncio

        asyncio.run(run_two_ticks())

        assert probe_calls["count"] == 1

    def test_sequential_ticks_both_run(self):
        from src.worker.scheduler import StandaloneScheduler

        uid = _create_due_user(103)
        probe_calls["count"] = 0

        async def fast_run(user_id):
            probe_calls["count"] += 1
            return MagicMock(status="completed", jobs_matched=0)

        mock_service = MagicMock()
        mock_service.get_due_users.return_value = [uid]
        mock_service.run_for_user = fast_run

        async def run_sequential():
            sched = StandaloneScheduler()
            with patch(
                "src.search.service.PersonalizedSearchService",
                return_value=mock_service,
            ):
                await sched._tick()
                await sched._tick()

        import asyncio

        asyncio.run(run_sequential())

        assert probe_calls["count"] == 2
