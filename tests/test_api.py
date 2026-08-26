"""Tests for the CareerOS REST API."""
import pytest
from fastapi.testclient import TestClient
from src.db import get_engine, init_models, create_session
from src.models.base import Base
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


class TestHealthRoutes:
    def test_health(self, client):
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

    def test_version(self, client):
        r = client.get("/version")
        assert r.status_code == 200
        assert r.json()["version"] == "5.0.0"

    def test_root(self, client):
        r = client.get("/")
        assert r.status_code == 200
        assert "CareerOS" in r.json()["name"]


class TestJobRoutes:
    def test_list_jobs_empty(self, client):
        r = client.get("/jobs")
        assert r.status_code == 200
        data = r.json()
        assert data["items"] == []
        assert data["total"] == 0

    def test_create_job_via_db(self, client):
        from src.models.job import Job
        engine = get_engine()
        Base.metadata.create_all(engine)
        db = create_session()

        job = Job(title="ML Engineer", company_name="Meta", source="linkedin", url="https://test.com")
        db.add(job)
        db.commit()
        db.close()

        r = client.get("/jobs")
        assert r.status_code == 200
        data = r.json()
        assert data["total"] == 1
        assert data["items"][0]["title"] == "ML Engineer"

    def test_get_job_not_found(self, client):
        r = client.get("/jobs/9999")
        assert r.status_code == 404


class TestApplicationRoutes:
    def test_list_applications_empty(self, client):
        r = client.get("/applications")
        assert r.status_code == 200
        assert isinstance(r.json(), list)
        assert len(r.json()) == 0

    def test_get_application_not_found(self, client):
        r = client.get("/applications/9999")
        assert r.status_code == 404

    def test_create_application(self, client):
        from src.models.job import Job
        engine = get_engine()
        Base.metadata.create_all(engine)
        db = create_session()

        job = Job(title="AI Engineer", company_name="Google", source="indeed")
        db.add(job)
        db.commit()
        job_id = job.id
        db.close()

        r = client.post("/applications", json={"job_id": job_id, "notes": "test"})
        assert r.status_code == 201
        data = r.json()
        assert data["job_id"] == job_id
        assert data["status"] == "discovered"
        assert data["company_name"] == "Google"

    def test_duplicate_application(self, client):
        from src.models.job import Job
        engine = get_engine()
        Base.metadata.create_all(engine)
        db = create_session()

        job = Job(title="Backend Engineer", company_name="Amazon", source="indeed")
        db.add(job)
        db.commit()
        job_id = job.id
        db.close()

        client.post("/applications", json={"job_id": job_id})
        r = client.post("/applications", json={"job_id": job_id})
        assert r.status_code == 409

    def test_update_status(self, client):
        from src.models.job import Job
        engine = get_engine()
        Base.metadata.create_all(engine)
        db = create_session()

        job = Job(title="Frontend Engineer", company_name="Netflix", source="linkedin")
        db.add(job)
        db.commit()
        job_id = job.id
        db.close()

        r = client.post("/applications", json={"job_id": job_id})
        app_id = r.json()["id"]

        r = client.patch(f"/applications/{app_id}/status", json={"status": "qualified"})
        assert r.status_code == 200
        assert r.json()["status"] == "qualified"

    def test_invalid_status_transition(self, client):
        from src.models.job import Job
        engine = get_engine()
        Base.metadata.create_all(engine)
        db = create_session()

        job = Job(title="DevOps Engineer", company_name="Microsoft", source="indeed")
        db.add(job)
        db.commit()
        job_id = job.id
        db.close()

        r = client.post("/applications", json={"job_id": job_id})
        app_id = r.json()["id"]

        r = client.patch(f"/applications/{app_id}/status", json={"status": "offer"})
        assert r.status_code == 400


class TestPolicyRoutes:
    def test_get_default_policy(self, client):
        r = client.get("/policy")
        assert r.status_code == 200
        data = r.json()
        assert data["max_applications_per_day"] == 10
        assert data["min_match_score"] == 70

    def test_update_policy(self, client):
        r = client.get("/policy")
        r = client.patch("/policy", json={"max_applications_per_day": 10})
        assert r.status_code == 200
        assert r.json()["max_applications_per_day"] == 10


class TestCareerRoutes:
    def test_analytics(self, client):
        r = client.get("/career/analytics")
        assert r.status_code == 200

    def test_strategy(self, client):
        r = client.get("/career/strategy")
        assert r.status_code == 200

    def test_recommendations(self, client):
        r = client.get("/career/recommendations")
        assert r.status_code == 200

    def test_graph(self, client):
        r = client.get("/career/graph")
        assert r.status_code == 200

    def test_predict_interview(self, client):
        r = client.post("/career/predict-interview", json={
            "fit_score": 75,
            "source": "linkedin",
            "company": "Google",
        })
        assert r.status_code == 200


class TestNetworkingRoutes:
    def test_list_contacts_empty(self, client):
        r = client.get("/networking/contacts")
        assert r.status_code == 200
        assert r.json() == []

    def test_create_contact(self, client):
        r = client.post("/networking/contacts", json={
            "name": "John Doe",
            "role": "Engineering Manager",
            "company_name": "Google",
            "email": "john@google.com",
        })
        assert r.status_code == 201
        data = r.json()
        assert data["name"] == "John Doe"
        assert data["company_name"] == "Google"

    def test_get_contact(self, client):
        r = client.post("/networking/contacts", json={"name": "Jane Smith"})
        contact_id = r.json()["id"]

        r = client.get(f"/networking/contacts/{contact_id}")
        assert r.status_code == 200
        assert r.json()["name"] == "Jane Smith"

    def test_delete_contact(self, client):
        r = client.post("/networking/contacts", json={"name": "To Delete"})
        contact_id = r.json()["id"]

        r = client.delete(f"/networking/contacts/{contact_id}")
        assert r.status_code == 204

        r = client.get(f"/networking/contacts/{contact_id}")
        assert r.status_code == 404

    def test_generate_outreach(self, client):
        r = client.post("/networking/outreach/generate", json={
            "contact_name": "Sarah",
            "company": "Meta",
            "job_title": "ML Engineer",
            "outreach_type": "recruiter_intro",
        })
        assert r.status_code == 200
        data = r.json()
        assert data["outreach_type"] == "recruiter_intro"
        assert len(data["body"]) > 0

    def test_interview_prep(self, client):
        r = client.post("/networking/interview-prep", json={
            "company": "Google",
            "role": "Senior ML Engineer",
        })
        assert r.status_code == 200
        data = r.json()
        assert data["behavioral_count"] >= 0
        assert data["technical_count"] >= 0
