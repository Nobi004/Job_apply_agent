"""Tests for AI connector command logging."""

import json
import os
import hashlib
from datetime import datetime, timedelta, timezone

import pytest

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")
os.environ.setdefault("TESTING", "true")
os.environ.setdefault("ENVIRONMENT", "test")

from fastapi.testclient import TestClient

from src.api.deps import get_current_candidate_id, get_current_user, get_current_user_id, get_db
from src.api.main import app
from src.auth import create_access_token, hash_password
from src.db import create_session, get_engine
from src.models.base import Base
from src.models.candidate import CandidateProfile
from src.models.integration_command_log import IntegrationCommandLog
from src.models.oauth import OAuthClient, OAuthGrant
from src.models.user import Subscription, User


@pytest.fixture
def client():
    """Create test client with fresh DB and auth override."""
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    db = create_session()
    user = User(
        email="test@example.com",
        username="testuser",
        hashed_password=hash_password("testpass123"),
        full_name="Test User",
        is_active=True,
        is_admin=False,
        email_verified_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()
    user_id = user.id
    sub = Subscription(user_id=user.id, plan="free", max_applications_per_month=100)
    db.add(sub)
    profile = CandidateProfile(user_id=user.id, name="Test User", email="test@example.com")
    db.add(profile)
    db.commit()
    db.close()

    token = create_access_token({"sub": str(user_id), "email": "test@example.com"})

    def override_get_current_user():
        db = create_session()
        u = db.query(User).filter(User.id == user_id).first()
        db.close()
        return u

    def override_get_current_user_id():
        return user_id

    def override_get_current_candidate_id():
        return profile.id

    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[get_current_user_id] = override_get_current_user_id
    app.dependency_overrides[get_current_candidate_id] = override_get_current_candidate_id
    app.dependency_overrides[get_db] = get_db

    with TestClient(app) as c:
        c.user_token = token
        c.user_id = user_id
        yield c

    app.dependency_overrides.clear()


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _seed_oauth_grant(db, user_id, client_name="chatgpt", scopes="ats:scan,jobs:read", token_value="test_access_token_123"):
    """Seed an oauth grant for testing, return the bearer token."""
    client = db.query(OAuthClient).filter(OAuthClient.name == client_name).first()
    if not client:
        client = OAuthClient(
            name=client_name,
            redirect_uri="https://example.com/callback",
            scopes=scopes,
            is_active=True,
        )
        db.add(client)
        db.flush()

    token_hash = hashlib.sha256(token_value.encode("utf-8")).hexdigest()

    grant = OAuthGrant(
        user_id=user_id,
        client_id=client.id,
        token_hash=token_hash,
        scopes=scopes,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    db.add(grant)
    db.commit()
    return token_value


class TestIntegrationCommandLogging:
    """Tests for command logging via GPT Actions tool routes."""

    def test_gpt_scan_resume_creates_log(self, client):
        """POST /integrations/scan_resume should create a command log entry."""
        db = create_session()
        bearer_token = _seed_oauth_grant(db, client.user_id, "chatgpt", "ats:scan")
        db.close()

        body = {"resume_text": "John Doe, Python Developer"}
        r = client.post(
            "/integrations/scan_resume",
            json=body,
            headers=auth_header(bearer_token),
        )
        assert r.status_code == 200, r.text

        # Verify log was created
        db = create_session()
        logs = db.query(IntegrationCommandLog).all()
        assert len(logs) == 1
        log = logs[0]
        assert log.user_id == client.user_id
        assert log.client == "chatgpt"
        assert log.tool_name == "scan_resume"
        assert log.status == "success"
        db.close()

    def test_gpt_create_application_creates_error_log(self, client):
        """POST /integrations/create_application should log even on error."""
        db = create_session()
        bearer_token = _seed_oauth_grant(db, client.user_id, "chatgpt", "jobs:write")
        db.close()

        body = {"job_id": 1}
        r = client.post(
            "/integrations/create_application",
            json=body,
            headers=auth_header(bearer_token),
        )
        assert r.status_code == 400  # job 1 doesn't exist, but log should still be created

        db = create_session()
        logs = db.query(IntegrationCommandLog).all()
        assert len(logs) == 1
        log = logs[0]
        assert log.tool_name == "create_application"
        assert log.status == "error"
        assert "Job not found" in log.error_message
        db.close()

    def test_get_command_logs_returns_own_logs_only(self, client):
        """GET /integrations/logs should only return the current user's logs."""
        db = create_session()
        bearer_token = _seed_oauth_grant(db, client.user_id, "chatgpt", "ats:scan")
        db.close()

        # Create a log via the tool endpoint
        client.post(
            "/integrations/scan_resume",
            json={"resume_text": "python developer"},
            headers=auth_header(bearer_token),
        )

        # Create a log for a different user directly in DB
        db = create_session()
        other_log = IntegrationCommandLog(
            user_id=99999,
            client="claude",
            tool_name="get_digest",
            status="success",
        )
        db.add(other_log)
        db.commit()
        db.close()

        # Fetch logs - should only see own log
        r = client.get(
            "/integrations/logs",
            headers=auth_header(bearer_token),
        )
        assert r.status_code == 200, r.text
        logs = r.json()
        assert len(logs) == 1
        assert logs[0]["user_id"] == client.user_id
        assert logs[0]["tool_name"] == "scan_resume"
        assert logs[0]["client"] == "chatgpt"
        assert logs[0]["status"] == "success"

    def test_get_command_log_detail(self, client):
        """GET /integrations/logs/{id} should return log details."""
        db = create_session()
        bearer_token = _seed_oauth_grant(db, client.user_id, "chatgpt", "ats:scan")
        db.close()

        body = {"resume_text": "python developer"}
        r = client.post(
            "/integrations/scan_resume",
            json=body,
            headers=auth_header(bearer_token),
        )
        assert r.status_code == 200

        # Get the log ID
        db = create_session()
        log = db.query(IntegrationCommandLog).first()
        log_id = log.id
        db.close()

        # Fetch the detail
        r = client.get(
            f"/integrations/logs/{log_id}",
            headers=auth_header(bearer_token),
        )
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["id"] == log_id
        assert data["tool_name"] == "scan_resume"
        assert data["client"] == "chatgpt"
        assert data["status"] == "success"

    def test_get_command_log_not_found(self, client):
        """GET /integrations/logs/{id} should return 404 for nonexistent log."""
        db = create_session()
        bearer_token = _seed_oauth_grant(db, client.user_id, "chatgpt", "ats:scan")
        db.close()

        r = client.get(
            "/integrations/logs/99999",
            headers=auth_header(bearer_token),
        )
        assert r.status_code == 404

    def test_get_command_log_filters_by_client(self, client):
        """GET /integrations/logs?client= should filter by client."""
        db = create_session()
        bearer_token = _seed_oauth_grant(db, client.user_id, "chatgpt", "ats:scan")
        db.close()

        # Create logs via tool endpoints
        client.post(
            "/integrations/scan_resume",
            json={"resume_text": "python"},
            headers=auth_header(bearer_token),
        )
        client.post(
            "/integrations/scan_resume",
            json={"resume_text": "java"},
            headers=auth_header(bearer_token),
        )

        # Also add a claude log directly
        db = create_session()
        claude_log = IntegrationCommandLog(
            user_id=client.user_id,
            client="claude",
            tool_name="get_digest",
            status="success",
        )
        db.add(claude_log)
        db.commit()
        db.close()

        # Filter by chatgpt
        r = client.get(
            "/integrations/logs?client=chatgpt",
            headers=auth_header(bearer_token),
        )
        assert r.status_code == 200
        logs = r.json()
        assert all(l["client"] == "chatgpt" for l in logs)
        assert len(logs) == 2

    def test_get_command_log_filters_by_status(self, client):
        """GET /integrations/logs?status= should filter by status."""
        db = create_session()
        bearer_token = _seed_oauth_grant(db, client.user_id, "chatgpt", "ats:scan")
        db.close()

        # Create an error log (scan nonexistent resume)
        client.post(
            "/integrations/scan_library_resume",
            json={"resume_id": 99999},
            headers=auth_header(bearer_token),
        )

        # Filter by error status
        r = client.get(
            "/integrations/logs?status=error",
            headers=auth_header(bearer_token),
        )
        assert r.status_code == 200
        logs = r.json()
        assert all(l["status"] == "error" for l in logs)
        assert len(logs) >= 1