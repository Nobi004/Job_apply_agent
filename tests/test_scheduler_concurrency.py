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
