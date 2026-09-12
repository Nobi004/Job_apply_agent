"""Tests for Sprint 6C: Email + Scheduling.

Tests email service, digest, webhook, scheduler, and notification routes.
"""
import os
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

os.environ.setdefault("LLM_PROVIDER", "ollama")
os.environ.setdefault("LLM_MODEL", "test-model")


from src.notifications.email_service import EmailService, EmailMessage
from src.notifications.digest import EmailDigest
from src.notifications.webhook import WebhookNotifier
from src.scheduler.job_scheduler import JobScheduler
from src.scheduler.jobs import scheduled_search_job, scheduled_followup_check, scheduled_digest_job


# ─────────────────────────────────────────────────────
# EmailMessage
# ─────────────────────────────────────────────────────

class TestEmailMessage:
    def test_create_message(self):
        msg = EmailMessage(
            to=["test@example.com"],
            subject="Test",
            body_text="Hello",
            body_html="<p>Hello</p>",
        )
        assert msg.to == ["test@example.com"]
        assert msg.subject == "Test"
        assert msg.body_text == "Hello"
        assert msg.from_email == ""

    def test_defaults(self):
        msg = EmailMessage(to=["a@b.com"], subject="S")
        assert msg.body_text == ""
        assert msg.cc == []
        assert msg.bcc == []
        assert msg.attachments == []


# ─────────────────────────────────────────────────────
# EmailService
# ─────────────────────────────────────────────────────

class TestEmailService:
    def test_init(self):
        svc = EmailService(provider="smtp", smtp_host="smtp.test.com")
        assert svc.provider == "smtp"
        assert svc.smtp_host == "smtp.test.com"

    def test_from_config(self):
        config = {
            "email_provider": "sendgrid",
            "sendgrid_api_key": "sg-test",
            "email_from": "test@example.com",
        }
        svc = EmailService.from_config(config)
        assert svc.provider == "sendgrid"
        assert svc.sendgrid_api_key == "sg-test"

    def test_send_unknown_provider(self):
        svc = EmailService(provider="unknown")
        msg = EmailMessage(to=["a@b.com"], subject="S", body_text="Hi")
        result = svc.send(msg)
        assert result["success"] is False
        assert "Unknown provider" in result["error"]

    @patch("src.notifications.email_service.smtplib")
    def test_send_smtp(self, mock_smtplib):
        mock_server = MagicMock()
        mock_smtplib.SMTP.return_value.__enter__ = lambda s: mock_server
        mock_smtplib.SMTP.return_value.__exit__ = MagicMock(return_value=False)

        svc = EmailService(provider="smtp", smtp_host="smtp.test.com", smtp_port=587)
        msg = EmailMessage(to=["a@b.com"], subject="Test", body_text="Hello")
        result = svc.send(msg)
        assert result["success"] is True
        assert result["provider"] == "smtp"

    @patch("src.notifications.email_service.smtplib")
    def test_send_smtp_error(self, mock_smtplib):
        mock_smtplib.SMTP.side_effect = Exception("Connection refused")
        svc = EmailService(provider="smtp")
        msg = EmailMessage(to=["a@b.com"], subject="Test", body_text="Hello")
        result = svc.send(msg)
        assert result["success"] is False
        assert "Connection refused" in result["error"]

    def test_send_notification(self):
        svc = EmailService(provider="unknown")
        result = svc.send_notification("a@b.com", "Test", "Body")
        # Will fail because provider is unknown, but should not crash
        assert "success" in result

    def test_sendgrid_missing_key(self):
        svc = EmailService(provider="sendgrid", sendgrid_api_key="")
        msg = EmailMessage(to=["a@b.com"], subject="S", body_text="H")
        with patch("builtins.__import__", side_effect=lambda name, *a, **k: __import__(name, *a, **k) if name != "requests" else MagicMock()):
            result = svc.send(msg)
            # Will fail due to missing requests, but should not crash
            assert "success" in result


# ─────────────────────────────────────────────────────
# EmailDigest
# ─────────────────────────────────────────────────────

class TestEmailDigest:
    def _make_digest(self):
        svc = EmailService(provider="smtp", from_email="test@example.com")
        return EmailDigest(svc)

    def test_generate_daily_digest(self):
        digest = self._make_digest()
        jobs = [
            {"title": "ML Engineer", "company": "Acme", "match_score": 85},
            {"title": "AI Dev", "company": "TechCo"},
        ]
        result = digest.generate_daily_digest(
            user_email="user@test.com",
            new_jobs=jobs,
            applications_sent=3,
            interviews=1,
            followups_due=2,
            match_stats={"average_score": 78.5},
        )
        assert "subject" in result
        assert "2" in result["subject"]  # 2 new jobs
        assert "ML Engineer" in result["body_text"]
        assert "Acme" in result["body_text"]
        assert "3" in result["body_text"]  # applications
        assert "html" in result["body_html"].lower() or "<div" in result["body_html"]

    def test_generate_daily_digest_no_jobs(self):
        digest = self._make_digest()
        result = digest.generate_daily_digest(
            user_email="user@test.com",
            new_jobs=[],
        )
        assert "0" in result["subject"]

    def test_generate_daily_digest_many_jobs(self):
        digest = self._make_digest()
        jobs = [{"title": f"Job {i}", "company": f"Co{i}"} for i in range(10)]
        result = digest.generate_daily_digest(user_email="u@t.com", new_jobs=jobs)
        assert "5 more" in result["body_text"]

    def test_send_daily_digest(self):
        digest = self._make_digest()
        with patch.object(digest.email, "send") as mock_send:
            mock_send.return_value = {"success": True, "provider": "smtp", "error": None}
            result = digest.send_daily_digest("u@t.com", [{"title": "ML Eng", "company": "Acme"}])
            assert result["success"] is True
            mock_send.assert_called_once()

    def test_generate_weekly_summary(self):
        digest = self._make_digest()
        stats = {
            "jobs_found": 25,
            "applications_sent": 15,
            "interviews": 3,
            "responses": 5,
            "avg_match_score": 72.5,
            "response_rate": 33.3,
        }
        result = digest.generate_weekly_summary("u@t.com", stats)
        assert "Weekly" in result["subject"]
        assert "25" in result["body_text"]
        assert "33.3" in result["body_text"]


# ─────────────────────────────────────────────────────
# WebhookNotifier
# ─────────────────────────────────────────────────────

class TestWebhookNotifier:
    def test_no_url(self):
        notifier = WebhookNotifier()
        result = notifier.send("test")
        assert result["success"] is False
        assert "No webhook URL" in result["error"]

    @patch("src.notifications.webhook.requests")
    def test_send_slack(self, mock_req):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_req.post.return_value = mock_resp

        notifier = WebhookNotifier(webhook_url="https://hooks.slack.com/test", webhook_type="slack")
        result = notifier.send("Hello", title="Test", level="info")
        assert result["success"] is True

    @patch("src.notifications.webhook.requests")
    def test_send_discord(self, mock_req):
        mock_resp = MagicMock()
        mock_resp.status_code = 204
        mock_req.post.return_value = mock_resp

        notifier = WebhookNotifier(webhook_url="https://discord.com/api/test", webhook_type="discord")
        result = notifier.send("Hello")
        assert result["success"] is True

    @patch("src.notifications.webhook.requests")
    def test_send_generic(self, mock_req):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_req.post.return_value = mock_resp

        notifier = WebhookNotifier(webhook_url="https://custom.webhook/test", webhook_type="custom")
        result = notifier.send("Hello")
        assert result["success"] is True

    @patch("src.notifications.webhook.requests")
    def test_send_error(self, mock_req):
        mock_resp = MagicMock()
        mock_resp.status_code = 500
        mock_resp.text = "Server error"
        mock_req.post.return_value = mock_resp

        notifier = WebhookNotifier(webhook_url="https://hooks.slack.com/test", webhook_type="slack")
        result = notifier.send("Hello")
        assert result["success"] is False

    @patch("src.notifications.webhook.requests")
    def test_send_new_jobs(self, mock_req):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_req.post.return_value = mock_resp

        notifier = WebhookNotifier(webhook_url="https://hooks.slack.com/test", webhook_type="slack")
        jobs = [
            {"title": "ML Engineer", "company": "Acme", "match_score": 85},
            {"title": "AI Dev", "company": "TechCo"},
        ]
        result = notifier.send_new_jobs(jobs)
        assert result["success"] is True

    def test_send_new_jobs_empty(self):
        notifier = WebhookNotifier(webhook_url="https://hooks.slack.com/test")
        result = notifier.send_new_jobs([])
        assert result["success"] is True

    @patch("src.notifications.webhook.requests")
    def test_send_application_update(self, mock_req):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_req.post.return_value = mock_resp

        notifier = WebhookNotifier(webhook_url="https://hooks.slack.com/test", webhook_type="slack")
        result = notifier.send_application_update("ML Engineer", "Acme", "interview")
        assert result["success"] is True

    @patch("src.notifications.webhook.requests")
    def test_send_followup_reminder(self, mock_req):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_req.post.return_value = mock_resp

        notifier = WebhookNotifier(webhook_url="https://hooks.slack.com/test", webhook_type="slack")
        result = notifier.send_followup_reminder("Sarah", "Acme", 7)
        assert result["success"] is True

    @patch("src.notifications.webhook.requests")
    def test_send_error_notification(self, mock_req):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_req.post.return_value = mock_resp

        notifier = WebhookNotifier(webhook_url="https://hooks.slack.com/test", webhook_type="slack")
        result = notifier.send_error("Something broke", context="Search pipeline")
        assert result["success"] is True


# ─────────────────────────────────────────────────────
# JobScheduler
# ─────────────────────────────────────────────────────

class TestJobScheduler:
    def test_init(self):
        scheduler = JobScheduler()
        status = scheduler.get_status()
        assert status["running"] is False
        assert status["job_count"] == 0

    def test_add_interval_job(self):
        scheduler = JobScheduler()
        dummy = lambda: None
        scheduler.add_interval_job(dummy, job_id="test_interval", seconds=300)
        status = scheduler.get_status()
        assert "test_interval" in status["jobs"]

    def test_add_cron_job(self):
        scheduler = JobScheduler()
        dummy = lambda: None
        scheduler.add_cron_job(dummy, job_id="test_cron", hour=8, minute=30)
        status = scheduler.get_status()
        assert "test_cron" in status["jobs"]
        assert status["jobs"]["test_cron"]["hour"] == 8

    def test_add_weekly_job(self):
        scheduler = JobScheduler()
        dummy = lambda: None
        scheduler.add_weekly_job(dummy, job_id="test_weekly", day_of_week="mon")
        status = scheduler.get_status()
        assert "test_weekly" in status["jobs"]

    def test_remove_job(self):
        scheduler = JobScheduler()
        dummy = lambda: None
        scheduler.add_interval_job(dummy, job_id="to_remove", seconds=60)
        scheduler.remove_job("to_remove")
        assert "to_remove" not in scheduler.get_status()["jobs"]

    def test_remove_nonexistent_job(self):
        scheduler = JobScheduler()
        scheduler.remove_job("nonexistent")  # Should not raise

    def test_start_stop(self):
        scheduler = JobScheduler()
        dummy = lambda: None
        scheduler.add_interval_job(dummy, job_id="test", seconds=3600)
        scheduler.start()
        assert scheduler.get_status()["running"] is True
        scheduler.stop()
        assert scheduler.get_status()["running"] is False

    def test_get_jobs(self):
        scheduler = JobScheduler()
        dummy = lambda: None
        scheduler.add_interval_job(dummy, job_id="j1", seconds=60)
        scheduler.add_cron_job(dummy, job_id="j2", hour=9)
        jobs = scheduler.get_jobs()
        assert len(jobs) == 2
        assert any(j["id"] == "j1" for j in jobs)
        assert any(j["id"] == "j2" for j in jobs)

    def test_replace_existing_job(self):
        scheduler = JobScheduler()
        dummy1 = lambda: None
        dummy2 = lambda: None
        scheduler.add_interval_job(dummy1, job_id="replace_me", seconds=60)
        scheduler.add_interval_job(dummy2, job_id="replace_me", seconds=120)
        # APScheduler handles replace_existing internally
        # Verify the job exists and is callable
        status = scheduler.get_status()
        assert "replace_me" in status["jobs"]
        assert status["jobs"]["replace_me"]["seconds"] == 120

    def test_run_job_now(self):
        scheduler = JobScheduler()
        called = []
        dummy = lambda: called.append(True)
        scheduler.add_interval_job(dummy, job_id="run_me", seconds=3600)
        scheduler.start()
        scheduler.run_job_now("run_me")
        assert len(called) == 1
        scheduler.stop()


# ─────────────────────────────────────────────────────
# Scheduled Job Functions
# ─────────────────────────────────────────────────────

class TestScheduledJobs:
    def test_scheduled_search_job_with_func(self):
        called = []
        func = lambda: called.append(True)
        scheduled_search_job(search_func=func)
        assert len(called) == 1

    def test_scheduled_search_job_without_func(self):
        scheduled_search_job()  # Should not raise

    def test_scheduled_followup_check_with_func(self):
        called = []
        func = lambda: [{"contact_name": "Sarah", "company": "Acme", "days_since": 7}]
        notif = lambda contact, company, days: called.append(contact)
        scheduled_followup_check(followup_func=func, notification_func=notif)
        assert len(called) == 1
        assert called[0] == "Sarah"

    def test_scheduled_followup_check_without_func(self):
        scheduled_followup_check()  # Should not raise

    def test_scheduled_followup_check_error(self):
        func = lambda: 1 / 0  # Will raise
        scheduled_followup_check(followup_func=func)  # Should not raise (caught)

    def test_scheduled_digest_job(self):
        called = []
        func = lambda email: called.append(email)
        scheduled_digest_job(digest_func=func, user_email="test@example.com")
        assert len(called) == 1
        assert called[0] == "test@example.com"

    def test_scheduled_digest_job_without_func(self):
        scheduled_digest_job()  # Should not raise


# ─────────────────────────────────────────────────────
# Notification API Routes
# ─────────────────────────────────────────────────────

from fastapi.testclient import TestClient
from src.db import get_engine, create_session
from src.models.base import Base
from src.models.user import User, Subscription
from src.api.main import app
from src.api.deps import get_current_user, get_current_user_id
from src.auth import hash_password


class TestNotificationRoutes:
    def _client(self):
        engine = get_engine()
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)

        db = create_session()
        user = User(
            email="testnotif@example.com",
            username="testnotif",
            hashed_password=hash_password("testpass123"),
            full_name="Test Notif User",
            is_active=True,
            is_admin=False,
            email_verified_at=datetime.now(timezone.utc),
        )
        db.add(user)
        db.flush()
        sub = Subscription(user_id=user.id, plan="free", max_applications_per_month=100)
        db.add(sub)
        db.commit()
        user_id = user.id
        db.close()

        def override():
            db = create_session()
            u = db.query(User).filter(User.id == user_id).first()
            db.close()
            return u

        def override_id():
            return user_id

        app.dependency_overrides[get_current_user] = override
        app.dependency_overrides[get_current_user_id] = override_id
        return TestClient(app)

    def test_get_preferences(self):
        client = self._client()
        resp = client.get("/notifications/preferences")
        assert resp.status_code == 200
        data = resp.json()
        assert "email_enabled" in data
        assert "digest_frequency" in data

    def test_update_preferences(self):
        client = self._client()
        prefs = {
            "email_enabled": True,
            "email_address": "test@example.com",
            "digest_frequency": "weekly",
        }
        resp = client.put("/notifications/preferences", json=prefs)
        assert resp.status_code == 200
        assert resp.json()["status"] == "updated"

    def test_notification_status(self):
        client = self._client()
        resp = client.get("/notifications/status")
        assert resp.status_code == 200
        data = resp.json()
        assert "email_configured" in data
        assert "webhook_configured" in data

    def test_test_notification_unknown_type(self):
        client = self._client()
        resp = client.post("/notifications/test", json={"type": "unknown"})
        assert resp.status_code == 400


# ─────────────────────────────────────────────────────
# Integration: Email + Scheduler
# ─────────────────────────────────────────────────────

class TestIntegration:
    def test_digest_with_email_service(self):
        svc = EmailService(provider="smtp", from_email="test@example.com")
        digest = EmailDigest(svc)

        with patch.object(svc, "send") as mock_send:
            mock_send.return_value = {"success": True, "provider": "smtp", "error": None}
            result = digest.send_daily_digest(
                "user@test.com",
                [{"title": "ML Engineer", "company": "Acme", "match_score": 85}],
                applications_sent=2,
                interviews=1,
            )
            assert result["success"] is True

    def test_webhook_with_scheduler(self):
        scheduler = JobScheduler()
        called = []
        dummy = lambda: called.append(True)
        scheduler.add_interval_job(dummy, job_id="webhook_job", seconds=60)
        assert scheduler.get_status()["job_count"] == 1

    def test_full_scheduler_lifecycle(self):
        scheduler = JobScheduler()
        search_results = []
        search_func = lambda: search_results.append({"title": "ML Eng"})

        scheduler.add_interval_job(
            lambda: search_func(),
            job_id="pipeline",
            seconds=3600,
        )
        scheduler.add_cron_job(
            lambda: None,
            job_id="digest",
            hour=8,
        )
        scheduler.start()
        assert scheduler.get_status()["running"] is True
        assert scheduler.get_status()["job_count"] == 2

        scheduler.run_job_now("pipeline")
        assert len(search_results) == 1

        scheduler.stop()
        assert scheduler.get_status()["running"] is False
