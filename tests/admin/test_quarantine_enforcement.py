"""C3 RED: quarantined document version blocks download and submission."""
import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")

from datetime import datetime, timezone

from fastapi.testclient import TestClient

from src.api.deps import get_current_candidate_id, get_current_user, get_current_user_id
from src.api.main import app
from src.auth import hash_password
from src.db import create_session, get_engine
from src.models.application import Application, ApplicationStatus
from src.models.base import Base
from src.models.candidate import CandidateProfile
from src.models.job import Job
from src.models.user import Subscription, User

from .helpers import provision_owner


def _setup():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = create_session()
    user = User(
        email="quar@example.com",
        username="quaruser",
        hashed_password=hash_password("test123"),
        is_active=True,
        email_verified_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()
    db.add(Subscription(user_id=user.id, plan="free", max_applications_per_month=100))
    profile = CandidateProfile(user_id=user.id, name="Q", email="quar@example.com")
    db.add(profile)
    db.flush()
    job = Job(title="T", company_name="C", source="test", url="https://example.com/q1", description="x")
    db.add(job)
    db.commit()
    uid, pid, jid = user.id, profile.id, job.id
    db.close()

    def _uid():
        return uid

    def _cid():
        return pid

    def _user():
        db2 = create_session()
        try:
            return db2.query(User).filter(User.id == uid).first()
        finally:
            db2.close()

    app.dependency_overrides[get_current_user_id] = _uid
    app.dependency_overrides[get_current_candidate_id] = _cid
    app.dependency_overrides[get_current_user] = _user
    return TestClient(app), uid, jid


def _teardown():
    app.dependency_overrides.clear()


def _staff_token(c):
    provision_owner()
    r = c.post("/api/admin/v1/auth/login", json={"email": "owner@example.com", "password": "OwnerPass1234!x"})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def test_quarantined_resume_blocks_download_and_submit(tmp_path):
    c, uid, jid = _setup()
    try:
        db = create_session()
        try:
            doc = tmp_path / "resume.pdf"
            doc.write_bytes(b"%PDF-fake")
            row = Application(
                job_id=jid, user_id=uid, status=ApplicationStatus.APPROVED, resume_path=str(doc),
            )
            db.add(row)
            db.commit()
            app_id = row.id
        finally:
            db.close()
        t = _staff_token(c)
        h = {"Authorization": f"Bearer {t}"}
        f = c.post(
            "/api/admin/v1/quality/findings",
            json={"dimension": "truth", "severity": "high", "application_id": app_id, "doc_type": "resume"},
            headers=h,
        )
        assert f.status_code == 201, f.text
        q = c.post(f"/api/admin/v1/quality/findings/{f.json()['id']}/quarantine", headers=h)
        assert q.status_code == 200, q.text
        # Any customer token works via dependency override; header ignored.
        r1 = c.get(f"/applications/{app_id}/download/resume", headers={"Authorization": "Bearer x"})
        assert r1.status_code == 409, f"expected quarantine block, got {r1.status_code}"
        r2 = c.post(f"/applications/{app_id}/submit", headers={"Authorization": "Bearer x"})
        assert r2.status_code == 409, f"expected quarantine block, got {r2.status_code}"
    finally:
        _teardown()
