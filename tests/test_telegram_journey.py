"""B3: Telegram journey tests.

Tests the full user journey: connect → digest → save → prepare application.
"""
import os
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")

from src.db import get_engine, create_session
from src.models.base import Base
from src.models.user import User, Subscription
from src.models.candidate import CandidateProfile
from src.models.user_telegram import UserTelegramConfig
from src.models.search_run import SearchRun
from src.models.job import Job
from src.models.user_job_state import UserJobState
from src.auth import hash_password
from datetime import datetime, timezone


@pytest.fixture(autouse=True)
def fresh_db():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


class TestPersonalizedDigest:
    def test_build_with_jobs(self):
        from src.alerts.personalized_digest import PersonalizedDigest

        mock_run = MagicMock()
        mock_run.jobs_discovered = 5
        mock_run.jobs_matched = 3
        mock_run.sources_attempted = 4
        mock_run.jobs_after_dedup = 4
        mock_run.jobs_after_history_filter = 3
        mock_run.duration_ms = 12000

        jobs = [
            {
                "title": "Python Dev",
                "company": "Acme",
                "location": "Remote",
                "url": "https://example.com/1",
                "match_score": 0.85,
                "skill_matches": ["Python", "FastAPI"],
                "skill_gaps": ["Kubernetes"],
                "remote": True,
            },
            {
                "title": "Backend Engineer",
                "company": "TechCo",
                "location": "Dhaka",
                "url": "https://example.com/2",
                "match_score": 0.72,
                "skill_matches": ["Python"],
                "skill_gaps": [],
                "remote": False,
            },
        ]

        digest = PersonalizedDigest()
        message = digest.build(mock_run, jobs, "Test User")

        assert "Python Dev" in message
        assert "Acme" in message
        assert "Backend Engineer" in message
        assert "Test User" in message
        assert "Match:" in message

    def test_build_with_no_jobs(self):
        from src.alerts.personalized_digest import PersonalizedDigest

        mock_run = MagicMock()
        mock_run.jobs_discovered = 0
        mock_run.jobs_matched = 0
        mock_run.sources_attempted = 0
        mock_run.jobs_after_dedup = 0
        mock_run.jobs_after_history_filter = 0
        mock_run.duration_ms = 0

        digest = PersonalizedDigest()
        message = digest.build(mock_run, [], "Test User")

        assert "No strong matches" in message or "no" in message.lower()

    def test_build_short_summary(self):
        from src.alerts.personalized_digest import PersonalizedDigest

        mock_run = MagicMock()
        mock_run.jobs_discovered = 10
        mock_run.jobs_matched = 5

        digest = PersonalizedDigest()
        summary = digest.build_short_summary(mock_run)

        assert "5" in summary
        assert "10" in summary


class TestTelegramAlerter:
    def test_send_digest_calls_bot(self):
        from src.alerts.telegram import TelegramAlerter

        alerter = TelegramAlerter()
        alerter.bot_token = "test_token"
        alerter.enabled = True

        mock_bot = MagicMock()
        mock_bot.send_message = AsyncMock()

        with patch.object(alerter, "_get_bot", return_value=mock_bot):
            import asyncio
            result = asyncio.run(alerter.send_digest("12345", "Test message"))

        assert result is True
        mock_bot.send_message.assert_called_once()

    def test_send_returns_false_without_token(self):
        from src.alerts.telegram import TelegramAlerter

        alerter = TelegramAlerter()
        alerter.bot_token = ""

        import asyncio
        result = asyncio.run(alerter.send_digest("12345", "Test message"))

        assert result is False

    def test_send_connection_confirmation(self):
        from src.alerts.telegram import TelegramAlerter

        alerter = TelegramAlerter()
        alerter.bot_token = "test_token"

        mock_bot = MagicMock()
        mock_bot.send_message = AsyncMock()

        with patch.object(alerter, "_get_bot", return_value=mock_bot):
            import asyncio
            result = asyncio.run(alerter.send_connection_confirmation("12345", "TestUser"))

        assert result is True

    def test_send_test_message(self):
        from src.alerts.telegram import TelegramAlerter

        alerter = TelegramAlerter()
        alerter.bot_token = "test_token"

        mock_bot = MagicMock()
        mock_bot.send_message = AsyncMock()

        with patch.object(alerter, "_get_bot", return_value=mock_bot):
            import asyncio
            result = asyncio.run(alerter.send_test_message("12345"))

        assert result is True

    def test_send_search_complete(self):
        from src.alerts.telegram import TelegramAlerter

        alerter = TelegramAlerter()
        alerter.bot_token = "test_token"

        mock_bot = MagicMock()
        mock_bot.send_message = AsyncMock()

        with patch.object(alerter, "_get_bot", return_value=mock_bot):
            import asyncio
            result = asyncio.run(alerter.send_search_complete("12345", matched=5, discovered=10))

        assert result is True


class TestUserTelegramConfig:
    def test_config_model_fields(self):
        db = create_session()
        user = User(
            email="tg@example.com",
            username="tguser",
            hashed_password=hash_password("test123"),
            full_name="TG User",
            is_active=True,
        )
        db.add(user)
        db.flush()

        config = UserTelegramConfig(
            user_id=user.id,
            chat_id="123456789",
            connected=True,
            notifications_enabled=True,
            digest_enabled=True,
        )
        db.add(config)
        db.commit()

        loaded = db.query(UserTelegramConfig).filter_by(user_id=user.id).first()
        assert loaded.chat_id == "123456789"
        assert loaded.connected is True
        assert loaded.notifications_enabled is True
        assert loaded.digest_enabled is True
        db.close()

    def test_config_default_values(self):
        db = create_session()
        user = User(
            email="tg2@example.com",
            username="tguser2",
            hashed_password=hash_password("test123"),
            full_name="TG User 2",
            is_active=True,
        )
        db.add(user)
        db.flush()

        config = UserTelegramConfig(user_id=user.id)
        db.add(config)
        db.commit()

        loaded = db.query(UserTelegramConfig).filter_by(user_id=user.id).first()
        assert loaded.connected is False
        assert loaded.notifications_enabled is True
        assert loaded.digest_enabled is True
        assert loaded.chat_id is None
        db.close()
