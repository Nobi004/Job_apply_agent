"""Tests for dashboard routes."""
import pytest
from fastapi.testclient import TestClient
from src.db import get_engine, init_models, create_session
from src.models.base import Base
from src.models.job import Job
from src.models.application import Application
from src.models.application import Application, ApplicationStatus
from src.api.main import app
from src.api.deps import get_db


@pytest.fixture
def client():
    """Create test client with fresh DB."""
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    app.dependency_overrides[get_db] = get_db
    with TestClient(app) as c:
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

    app1 = Application(job_id=jobs[0].id, status=ApplicationStatus.APPLIED)
    app2 = Application(job_id=jobs[1].id, status=ApplicationStatus.INTERVIEW)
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
        assert "5.0" in r.json()["version"]
