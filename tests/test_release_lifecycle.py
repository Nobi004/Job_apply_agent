"""REL-007 release lifecycle E2E — full user journey in one test.

Journey order (binding): register -> login -> profile -> upload -> parse ->
confirm-import -> primary -> job -> ATS -> recommend -> application ->
artifact -> state update -> persistence re-verify.

Pattern note: this module follows the in-tree test DB pattern from
tests/test_e2e_mvp.py and tests/test_resumes.py (fresh SQLite via
Base.metadata.drop_all/create_all + real FastAPI deps, no invented
fixtures). There is no POST /jobs route, so the "create job" step seeds
a Job row through the session — the same approach test_e2e_mvp.py uses.
Persistence is proven by re-reading through a brand-new session plus
fresh GETs; the true `docker compose restart` proof lives in the manual
staging script (docs/release/STAGING_E2E_SCRIPT.md).

No secrets are logged: tokens live only in local variables/headers.
"""

import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")
os.environ.setdefault("TESTING", "true")
os.environ.setdefault("ENVIRONMENT", "test")

import shutil
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from src.api.main import app
from src.config import get_resumes_dir
from src.db import create_session, get_engine
from src.models.base import Base
from src.models.job import Job
from src.models.user import User

EMAIL = "lifecycle@example.com"
USERNAME = "lifecycle"
PASSWORD = "LifecycleE2E-pass-01"
RESUME_BODY = (
    b"Lifecycle User\nlifecycle@example.com\n+1-555-0199\n"
    b"Skills: Python, SQL, Docker\n"
    b"Experience:\nSenior Backend Dev at Acme (2020-2024)"
)
JD_TEXT = (
    "Senior Python backend role requiring Python, SQL, and Docker. "
    "Ship FastAPI services on PostgreSQL in a remote team. "
) * 10


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _fresh_db():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


def test_release_lifecycle_journey():
    _fresh_db()
    user_id = None
    try:
        with TestClient(app) as client:
            # 1. register -> 201
            r = client.post(
                "/auth/register",
                json={
                    "email": EMAIL,
                    "username": USERNAME,
                    "password": PASSWORD,
                    "full_name": "Lifecycle User",
                },
            )
            assert r.status_code == 201, r.text
            reg = r.json()
            assert reg["access_token"]
            assert reg["user"]["email"] == EMAIL
            user_id = reg["user"]["id"]

            # Test shortcut: mark the address verified directly so the
            # login gate (403 until verified) can be exercised end to end
            # without depending on outbound email/OTP delivery.
            db = create_session()
            try:
                user = db.query(User).filter_by(email=EMAIL).first()
                assert user is not None
                user.email_verified_at = datetime.now(timezone.utc)
                db.commit()
            finally:
                db.close()

            # 2. login -> 200
            r = client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD})
            assert r.status_code == 200, r.text
            token = r.json()["access_token"]
            assert token
            headers = _auth(token)

            # 3. profile read + update
            r = client.get("/profile", headers=headers)
            assert r.status_code == 200, r.text
            assert r.json()["email"] == EMAIL
            r = client.put(
                "/profile",
                json={"title": "Senior Backend Developer"},
                headers=headers,
            )
            assert r.status_code == 200, r.text
            assert r.json()["title"] == "Senior Backend Developer"

            # 4. upload resume -> 201 (parse happens server-side)
            r = client.post(
                "/resumes",
                files={"file": ("resume.txt", RESUME_BODY, "text/plain")},
                data={"label": "Backend", "role_tag": "backend"},
                headers=headers,
            )
            assert r.status_code == 201, r.text
            resume = r.json()
            resume_id = resume["id"]
            # 5. parse preview asserted inline
            assert resume["parsed"]["contact"]["email"] == "lifecycle@example.com"
            assert "Python" in resume["parsed"]["skills"]

            # 6. retrieve -> 200
            r = client.get(f"/resumes/{resume_id}", headers=headers)
            assert r.status_code == 200, r.text
            assert r.json()["id"] == resume_id

            # 7. confirm-import merges only the listed fields
            r = client.post(
                f"/resumes/{resume_id}/confirm",
                json={"fields": {"skills": ["Python"]}, "mark_primary": True},
                headers=headers,
            )
            assert r.status_code == 200, r.text
            assert r.json()["merged"] == {"skills": 1}

            # 8. set primary (idempotent re-assert after confirm's mark_primary)
            r = client.patch(f"/resumes/{resume_id}/primary", headers=headers)
            assert r.status_code == 200, r.text
            assert r.json()["is_primary"] is True

            # 9. create job (seeded via session; no POST /jobs route exists)
            db = create_session()
            try:
                job = Job(
                    title="Senior Backend Developer",
                    company_name="Acme",
                    source="LifecycleE2E",
                    url="https://example.com/lifecycle-job-1",
                    description=JD_TEXT,
                    location="Remote",
                    remote=True,
                )
                db.add(job)
                db.commit()
                job_id = job.id
            finally:
                db.close()

            # 10. ATS check resume vs pasted JD -> 200
            r = client.post(
                "/ats/check",
                json={"resume_id": resume_id, "jd_text": JD_TEXT},
                headers=headers,
            )
            assert r.status_code == 200, r.text
            assert 0 <= r.json()["score"] <= 100

            # 11. recommend the best library resume for the job
            r = client.get(
                f"/applications/recommend-resume?job_id={job_id}",
                headers=headers,
            )
            assert r.status_code == 200, r.text
            assert r.json()["resume_id"] == resume_id

            # 12. create application linked to the resume -> 201
            r = client.post(
                "/applications",
                json={"job_id": job_id, "resume_id": resume_id, "notes": "REL-007 journey"},
                headers=headers,
            )
            assert r.status_code == 201, r.text
            created = r.json()
            app_id = created["id"]
            assert created["status"] == "discovered"
            assert created["source_resume_id"] == resume_id

            # 13. attach artifact (generated-package document row)
            db = create_session()
            try:
                from src.models.resume import Resume

                storage_path = (
                    db.query(Resume).filter_by(id=resume_id).first().storage_path
                )
            finally:
                db.close()
            r = client.post(
                f"/applications/{app_id}/documents",
                params={
                    "doc_type": "resume",
                    "file_path": storage_path,
                    "quality_score": 80,
                    "truth_level": "USER_PROVIDED",
                },
                headers=headers,
            )
            assert r.status_code == 201, r.text
            assert r.json()["file_path"] == storage_path

            # 14. state update discovered -> qualified -> 200
            r = client.patch(
                f"/applications/{app_id}/status",
                json={"status": "qualified", "trigger": "user_action"},
                headers=headers,
            )
            assert r.status_code == 200, r.text
            assert r.json()["status"] == "qualified"

            # 15. persistence: fresh session + fresh GETs see the same rows
            db = create_session()
            try:
                from src.models.application import Application
                from src.models.resume import Resume

                persisted_app = (
                    db.query(Application).filter_by(id=app_id).first()
                )
                assert persisted_app is not None
                assert persisted_app.status.value == "qualified"
                persisted_resume = db.query(Resume).filter_by(id=resume_id).first()
                assert persisted_resume is not None
                assert persisted_resume.is_primary is True
            finally:
                db.close()

            r = client.get(f"/applications/{app_id}", headers=headers)
            assert r.status_code == 200, r.text
            assert r.json()["status"] == "qualified"
            r = client.get(f"/resumes/{resume_id}", headers=headers)
            assert r.status_code == 200, r.text
            assert r.json()["is_primary"] is True
    finally:
        app.dependency_overrides.clear()
        if user_id is not None:
            shutil.rmtree(get_resumes_dir() / str(user_id), ignore_errors=True)
