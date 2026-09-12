"""E2E MVP test — proves the full user journey works.

Each test is self-contained and creates its own data, verifying one journey step.
"""

import os
from datetime import datetime, timezone

import pytest

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")

from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from src.api.deps import get_current_candidate_id, get_current_user, get_current_user_id, get_db
from src.api.main import app
from src.auth import create_access_token, hash_password
from src.db import create_session, get_engine
from src.models.base import Base
from src.models.candidate import CandidateProfile, CandidateSkill
from src.models.job import Job
from src.models.search_preferences import SearchPreferences
from src.models.user import Subscription, User


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _setup_db():
    """Create fresh DB with user, profile, skills, search prefs."""
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    db = create_session()
    user = User(
        email="e2e@example.com",
        username="e2euser",
        hashed_password=hash_password("e2etest123"),
        full_name="E2E Test User",
        is_active=True,
        is_admin=False,
        email_verified_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()

    sub = Subscription(user_id=user.id, plan="free", max_applications_per_month=100)
    db.add(sub)

    profile = CandidateProfile(
        user_id=user.id,
        name="E2E Test User",
        email="e2e@example.com",
        title="Python Developer",
        location="Dhaka",
    )
    db.add(profile)
    db.flush()

    skill = CandidateSkill(
        candidate_id=profile.id,
        name="Python",
        category="programming",
        proficiency="advanced",
        is_primary=True,
    )
    db.add(skill)

    search_prefs = SearchPreferences(
        user_id=user.id,
        frequency="daily",
        preferred_hour=9,
        timezone="Asia/Dhaka",
        keywords="python, fastapi",
        sources="remote",
        min_match_score=0.3,
        max_results_per_search=10,
    )
    db.add(search_prefs)
    db.commit()

    user_id = user.id
    profile_id = profile.id
    db.close()

    return user_id, profile_id


def _make_client(user_id, profile_id):
    """Create a TestClient with auth overrides."""
    user_token = create_access_token({"sub": str(user_id), "email": "e2e@example.com"})

    def override_get_current_user():
        db = create_session()
        u = db.query(User).filter(User.id == user_id).first()
        db.close()
        return u

    def override_get_current_user_id():
        return user_id

    def override_get_current_candidate_id():
        return profile_id

    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[get_current_user_id] = override_get_current_user_id
    app.dependency_overrides[get_current_candidate_id] = override_get_current_candidate_id
    app.dependency_overrides[get_db] = get_db

    client = TestClient(app)
    client.user_token = user_token
    client.user_id = user_id
    client.profile_id = profile_id
    return client


@pytest.fixture(autouse=True)
def cleanup():
    yield
    app.dependency_overrides.clear()


class TestE2EProfile:
    """Step 1-3: Profile creation, update, skills."""

    def test_read_profile(self):
        user_id, profile_id = _setup_db()
        c = _make_client(user_id, profile_id)
        r = c.get("/profile", headers=_auth(c.user_token))
        assert r.status_code == 200
        data = r.json()
        assert data["name"] == "E2E Test User"
        assert data["email"] == "e2e@example.com"

    def test_update_profile(self):
        user_id, profile_id = _setup_db()
        c = _make_client(user_id, profile_id)
        r = c.put(
            "/profile",
            json={"years_experience": 5.0, "willing_to_relocate": True},
            headers=_auth(c.user_token),
        )
        assert r.status_code == 200
        data = r.json()
        assert data["years_experience"] == 5.0
        assert data["willing_to_relocate"] is True

    def test_add_skills(self):
        user_id, profile_id = _setup_db()
        c = _make_client(user_id, profile_id)

        r = c.post(
            "/profile/skills",
            json={"name": "FastAPI", "category": "framework", "proficiency": "advanced", "is_primary": True},
            headers=_auth(c.user_token),
        )
        assert r.status_code == 201

        r = c.post(
            "/profile/skills",
            json={"name": "PostgreSQL", "category": "database", "proficiency": "intermediate"},
            headers=_auth(c.user_token),
        )
        assert r.status_code == 201

        r = c.get("/profile/skills", headers=_auth(c.user_token))
        assert r.status_code == 200
        assert len(r.json()) == 3


class TestE2ESearchPreferences:
    """Step 4-5: Search settings read/update."""

    def test_read_search_settings(self):
        user_id, profile_id = _setup_db()
        c = _make_client(user_id, profile_id)
        r = c.get("/profile/search-settings", headers=_auth(c.user_token))
        assert r.status_code == 200
        data = r.json()
        assert data["frequency"] == "daily"
        assert data["timezone"] == "Asia/Dhaka"

    def test_update_search_settings(self):
        user_id, profile_id = _setup_db()
        c = _make_client(user_id, profile_id)
        r = c.put(
            "/profile/search-settings",
            json={"keywords": "python, fastapi, sqlalchemy", "max_results_per_search": 15},
            headers=_auth(c.user_token),
        )
        assert r.status_code == 200
        data = r.json()
        assert "sqlalchemy" in data["keywords"]
        assert data["max_results_per_search"] == 15


class TestE2ESearchNow:
    """Step 6-7: Search Now trigger and run persistence."""

    SAMPLE_JOBS = [
        {
            "title": "Senior Python Dev",
            "company": "Acme",
            "url": "https://example.com/1",
            "location": "Remote",
            "tags": ["python"],
        },
        {
            "title": "Backend Engineer",
            "company": "TechStart",
            "url": "https://example.com/2",
            "location": "Dhaka",
            "tags": ["python"],
        },
    ]

    def test_search_now_mocked(self):
        user_id, profile_id = _setup_db()
        c = _make_client(user_id, profile_id)

        async def mock_search_all(keywords):
            return self.SAMPLE_JOBS

        with patch("src.search.service.JobAggregator") as MockAgg:
            instance = MockAgg.return_value
            instance.search_all = mock_search_all
            instance.get_health.return_value = {"RemoteOKScraper": {"status": "ok", "jobs_found": 2}}
            instance.close = AsyncMock()

            r = c.post("/search/now", headers=_auth(c.user_token))
            assert r.status_code == 200
            data = r.json()
            assert data["status"] == "completed"
            assert data["search_run_id"] > 0

    def test_search_runs_recorded(self):
        user_id, profile_id = _setup_db()
        c = _make_client(user_id, profile_id)

        async def mock_search_all(keywords):
            return self.SAMPLE_JOBS

        with patch("src.search.service.JobAggregator") as MockAgg:
            instance = MockAgg.return_value
            instance.search_all = mock_search_all
            instance.get_health.return_value = {"RemoteOKScraper": {"status": "ok", "jobs_found": 2}}
            instance.close = AsyncMock()

            c.post("/search/now", headers=_auth(c.user_token))

        r = c.get("/search/runs", headers=_auth(c.user_token))
        assert r.status_code == 200
        runs = r.json()
        assert len(runs) >= 1
        assert runs[0]["status"] == "completed"

    def test_search_metrics(self):
        user_id, profile_id = _setup_db()
        c = _make_client(user_id, profile_id)

        async def mock_search_all(keywords):
            return self.SAMPLE_JOBS

        with patch("src.search.service.JobAggregator") as MockAgg:
            instance = MockAgg.return_value
            instance.search_all = mock_search_all
            instance.get_health.return_value = {"RemoteOKScraper": {"status": "ok", "jobs_found": 2}}
            instance.close = AsyncMock()

            c.post("/search/now", headers=_auth(c.user_token))

        r = c.get("/search/metrics", headers=_auth(c.user_token))
        assert r.status_code == 200
        data = r.json()
        assert data["total_runs"] >= 1
        assert isinstance(data["success_rate"], (int, float))


class TestE2EJobActions:
    """Step 8-9, 17: Save, ignore, list saved jobs."""

    def test_save_job(self):
        user_id, profile_id = _setup_db()
        c = _make_client(user_id, profile_id)

        db = create_session()
        job = Job(title="Test Job", company_name="TestCo", source="RemoteOKScraper", url="https://example.com/j1")
        db.add(job)
        db.commit()
        job_id = job.id
        db.close()

        r = c.post(f"/search/jobs/{job_id}/save", headers=_auth(c.user_token))
        assert r.status_code == 200
        assert r.json()["action"] == "save"

    def test_list_saved_jobs(self):
        user_id, profile_id = _setup_db()
        c = _make_client(user_id, profile_id)

        db = create_session()
        job = Job(title="Saved Job", company_name="SaveCo", source="RemoteOKScraper", url="https://example.com/j2")
        db.add(job)
        db.commit()
        job_id = job.id
        db.close()

        c.post(f"/search/jobs/{job_id}/save", headers=_auth(c.user_token))
        r = c.get("/search/jobs/saved", headers=_auth(c.user_token))
        assert r.status_code == 200
        saved = r.json()
        assert len(saved) >= 1
        assert any(j["title"] == "Saved Job" for j in saved)

    def test_ignore_job(self):
        user_id, profile_id = _setup_db()
        c = _make_client(user_id, profile_id)

        db = create_session()
        job = Job(title="Ignore Me", company_name="IgnoreCo", source="RemoteOKScraper", url="https://example.com/j3")
        db.add(job)
        db.commit()
        job_id = job.id
        db.close()

        r = c.post(f"/search/jobs/{job_id}/ignore", headers=_auth(c.user_token))
        assert r.status_code == 200
        assert r.json()["action"] == "ignore"


class TestE2EApplications:
    """Step 10-11: Create and update applications."""

    def test_create_application(self):
        user_id, profile_id = _setup_db()
        c = _make_client(user_id, profile_id)

        db = create_session()
        job = Job(title="Apply Here", company_name="ApplyCo", source="RemoteOKScraper", url="https://example.com/a1")
        db.add(job)
        db.commit()
        job_id = job.id
        db.close()

        r = c.post(
            "/applications",
            json={"job_id": job_id, "notes": "Test application"},
            headers=_auth(c.user_token),
        )
        assert r.status_code == 201
        data = r.json()
        assert data["status"] == "discovered"
        assert data["job_title"] == "Apply Here"

    def test_update_application_status(self):
        user_id, profile_id = _setup_db()
        c = _make_client(user_id, profile_id)

        db = create_session()
        job = Job(title="Status Test", company_name="StatusCo", source="RemoteOKScraper", url="https://example.com/s1")
        db.add(job)
        db.commit()
        job_id = job.id
        db.close()

        r = c.post(
            "/applications",
            json={"job_id": job_id, "notes": ""},
            headers=_auth(c.user_token),
        )
        app_id = r.json()["id"]

        transitions = [
            "qualified",
            "shortlisted",
            "prepared",
            "ready_to_apply",
            "applied",
            "submitted",
        ]
        for status in transitions:
            r = c.patch(
                f"/applications/{app_id}/status",
                json={"status": status, "trigger": "user_action"},
                headers=_auth(c.user_token),
            )
            assert r.status_code == 200, f"Failed transition to {status}: {r.json()}"
            assert r.json()["status"] == status

    def test_list_applications(self):
        user_id, profile_id = _setup_db()
        c = _make_client(user_id, profile_id)

        db = create_session()
        job = Job(title="List Test", company_name="ListCo", source="RemoteOKScraper", url="https://example.com/l1")
        db.add(job)
        db.commit()
        job_id = job.id
        db.close()

        c.post("/applications", json={"job_id": job_id, "notes": ""}, headers=_auth(c.user_token))
        r = c.get("/applications", headers=_auth(c.user_token))
        assert r.status_code == 200
        assert len(r.json()) >= 1


class TestE2EDashboard:
    """Step 12-13, 18: Dashboard stats and pipeline."""

    def test_dashboard_stats(self):
        user_id, profile_id = _setup_db()
        c = _make_client(user_id, profile_id)

        db = create_session()
        job = Job(title="Dash Job", company_name="DashCo", source="RemoteOKScraper", url="https://example.com/d1")
        db.add(job)
        db.commit()
        job_id = job.id
        db.close()

        c.post("/applications", json={"job_id": job_id, "notes": ""}, headers=_auth(c.user_token))
        r = c.get("/dashboard/stats", headers=_auth(c.user_token))
        assert r.status_code == 200
        data = r.json()
        assert data["total_jobs"] >= 1
        assert data["total_applications"] >= 1

    def test_dashboard_pipeline(self):
        user_id, profile_id = _setup_db()
        c = _make_client(user_id, profile_id)
        r = c.get("/dashboard/pipeline", headers=_auth(c.user_token))
        assert r.status_code == 200
        data = r.json()
        assert "funnel" in data
        assert len(data["funnel"]) > 0


class TestE2EHealthProbes:
    """Step 14-15: Health, readiness, and version endpoints."""

    def test_health(self):
        user_id, profile_id = _setup_db()
        c = _make_client(user_id, profile_id)
        r = c.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] in ("ok", "degraded")

    def test_ready(self):
        user_id, profile_id = _setup_db()
        c = _make_client(user_id, profile_id)
        r = c.get("/ready")
        assert r.status_code == 200
        data = r.json()
        assert "status" in data
        assert "dependencies" in data

    def test_version(self):
        user_id, profile_id = _setup_db()
        c = _make_client(user_id, profile_id)
        r = c.get("/version")
        assert r.status_code == 200
        assert "version" in r.json()
