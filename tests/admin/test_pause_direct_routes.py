"""A1 RED: durable generation/submissions pause must block direct API routes (fail-closed)."""
import os
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")

from fastapi.testclient import TestClient

from src.admin.pauses import set_pause_db
from src.api.deps import get_current_candidate_id, get_current_user, get_current_user_id
from src.api.main import app
from src.auth import create_access_token, hash_password
from src.db import create_session, get_engine
from src.models.application import Application, ApplicationStatus
from src.models.base import Base
from src.models.candidate import CandidateProfile
from src.models.job import Job
from src.models.user import Subscription, User


def _setup():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = create_session()
    user = User(
        email="pausedirect@example.com",
        username="pausedirect",
        hashed_password=hash_password("test123"),
        full_name="Pause Direct",
        is_active=True,
        email_verified_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()
    db.add(Subscription(user_id=user.id, plan="free", max_applications_per_month=100))
    profile = CandidateProfile(user_id=user.id, name="Pause Direct", email="pausedirect@example.com")
    db.add(profile)
    db.flush()
    job = Job(title="T", company_name="C", source="test", url="https://example.com/pd1", description="x")
    db.add(job)
    db.commit()
    user_id, job_id, profile_id = user.id, job.id, profile.id
    db.close()
    token = create_access_token({"sub": str(user_id), "email": "pausedirect@example.com"})

    def _uid():
        return user_id

    def _cid():
        return profile_id

    def _user():
        db2 = create_session()
        try:
            return db2.query(User).filter(User.id == user_id).first()
        finally:
            db2.close()

    app.dependency_overrides[get_current_user_id] = _uid
    app.dependency_overrides[get_current_candidate_id] = _cid
    app.dependency_overrides[get_current_user] = _user
    client = TestClient(app)
    return client, token, user_id, job_id


def _teardown_pause(scope):
    db = create_session()
    try:
        set_pause_db(db, scope, False)
    except Exception:
        pass
    finally:
        db.close()


def test_direct_resume_blocked_when_generation_paused():
    client, token, user_id, job_id = _setup()
    try:
        h = {"Authorization": f"Bearer {token}"}
        r = client.post("/applications", json={"job_id": job_id, "notes": ""}, headers=h)
        assert r.status_code in (200, 201), r.text
        app_id = r.json()["id"]

        db = create_session()
        try:
            set_pause_db(db, "generation", True, reason="incident", actor="test")
        finally:
            db.close()

        calls = {"n": 0}

        class FakeGen:
            def generate(self, job_dict):
                calls["n"] += 1
                return {"pdf": "/tmp/fake.pdf", "docx": "/tmp/fake.docx"}

        with patch("src.apply.resume_generator.ResumeGenerator", return_value=FakeGen()):
            r2 = client.post(f"/applications/{app_id}/generate-resume", headers=h)
        assert r2.status_code == 503, f"expected paused 503, got {r2.status_code}: {r2.text}"
        assert calls["n"] == 0, f"generator invoked {calls['n']}x while paused"
    finally:
        _teardown_pause("generation")
        app.dependency_overrides.clear()


def test_direct_submit_blocked_when_submissions_paused():
    client, token, user_id, job_id = _setup()
    try:
        h = {"Authorization": f"Bearer {token}"}
        db = create_session()
        try:
            row = Application(job_id=job_id, user_id=user_id, status=ApplicationStatus.APPROVED)
            db.add(row)
            db.commit()
            app_id = row.id
            set_pause_db(db, "submissions", True, reason="incident", actor="test")
        finally:
            db.close()
        r2 = client.post(f"/applications/{app_id}/submit", headers=h)
        assert r2.status_code == 503, f"expected paused 503, got {r2.status_code}: {r2.text}"
    finally:
        _teardown_pause("submissions")
        app.dependency_overrides.clear()


def test_pause_fail_closed_on_db_error():
    from src.admin import pauses

    class BrokenDB:
        def query(self, *a, **k):
            raise RuntimeError("db down")

    try:
        pauses.require_unpaused_strict(BrokenDB(), "generation")
    except pauses.PauseActive:
        return
    raise AssertionError("require_unpaused_strict must raise PauseActive when DB unreadable")
