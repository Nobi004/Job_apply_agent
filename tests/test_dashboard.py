"""Tests for dashboard routes."""

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from src.api.deps import get_current_user, get_current_user_id, get_db
from src.api.main import app
from src.auth import hash_password
from src.db import create_session, get_engine
from src.models.application import Application, ApplicationStatus
from src.models.base import Base
from src.models.job import Job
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
    sub = Subscription(user_id=user.id, plan="free", max_applications_per_month=100)
    db.add(sub)
    db.commit()
    user_id = user.id
    db.close()

    def override_get_current_user():
        db = create_session()
        u = db.query(User).filter(User.id == user_id).first()
        db.close()
        return u

    def override_get_current_user_id():
        return user_id

    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[get_current_user_id] = override_get_current_user_id
    app.dependency_overrides[get_db] = get_db
    with TestClient(app) as c:
        c.user_id = user_id
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def populated_db(client):
    """Populate DB with sample data."""
    db = create_session()
    jobs = [
        Job(title="ML Engineer", company_name="Google", source="linkedin", total_score=85),
        Job(title="Backend Dev", company_name="Amazon", source="indeed", total_score=70),
        Job(title="Data Scientist", company_name="Meta", source="linkedin", total_score=90),
    ]
    for j in jobs:
        db.add(j)
    db.commit()

    app1 = Application(user_id=client.user_id, job_id=jobs[0].id, status=ApplicationStatus.APPLIED)
    app2 = Application(user_id=client.user_id, job_id=jobs[1].id, status=ApplicationStatus.INTERVIEW)
    db.add_all([app1, app2])
    db.commit()
    db.close()


class TestDashboard:
    def test_stats_empty(self, client):
        r = client.get("/dashboard/stats")
        assert r.status_code == 200
        data = r.json()
        assert data["total_jobs"] == 0
        assert data["total_applications"] == 0

    def test_stats_populated(self, client, populated_db):
        r = client.get("/dashboard/stats")
        assert r.status_code == 200
        data = r.json()
        assert data["total_jobs"] == 3
        assert data["total_applications"] == 2
        assert "linkedin" in data["jobs_by_source"]

    def test_pipeline(self, client, populated_db):
        r = client.get("/dashboard/pipeline")
        assert r.status_code == 200
        data = r.json()
        assert len(data["funnel"]) == 7
        applied = next(s for s in data["funnel"] if s["stage"] == "applied")
        assert applied["count"] == 1

    def test_activity(self, client, populated_db):
        r = client.get("/dashboard/activity")
        assert r.status_code == 200
        data = r.json()
        assert len(data["activity"]) == 2
        assert data["activity"][0]["job_title"] in ["ML Engineer", "Backend Dev"]

    def test_health(self, client):
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

    def test_version(self, client):
        r = client.get("/version")
        assert r.status_code == 200
        assert "0.2.0" in r.json()["version"]
