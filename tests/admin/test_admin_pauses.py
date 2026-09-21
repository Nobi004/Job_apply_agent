"""F06: pauses gate real execution paths with durable cross-process state."""

import asyncio

from fastapi.testclient import TestClient

from src.api.main import app
from src.auth import hash_password
from src.db import create_session, get_engine
from src.models.application import Application, ApplicationStatus
from src.models.base import Base
from src.models.job import Job
from src.models.user import User

from .helpers import provision_owner


def _client():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return TestClient(app)


def _token(c):
    provision_owner()
    r = c.post("/api/admin/v1/auth/login", json={"email": "owner@example.com", "password": "OwnerPass1234!x"})
    t = r.json()["access_token"]
    s = c.post(
        "/api/admin/v1/auth/step-up",
        json={"password": "OwnerPass1234!x"},
        headers={"Authorization": f"Bearer {t}"},
    )
    assert s.status_code == 200, s.text
    return t


def test_unknown_pause_scope_rejected():
    c = _client()
    h = {"Authorization": f"Bearer {_token(c)}"}
    r = c.post("/api/admin/v1/platform/pauses", json={"scope": "everything", "paused": True}, headers=h)
    assert r.status_code == 422, r.text


def test_pause_blocks_search_in_fresh_session():
    c = _client()
    h = {"Authorization": f"Bearer {_token(c)}"}
    assert (
        c.post(
            "/api/admin/v1/platform/pauses",
            json={"scope": "ingestion", "paused": True, "reason": "incident"},
            headers=h,
        ).status_code
        == 200
    )
    # Fresh session = separate worker process view of the same database.
    from src.search.service import PersonalizedSearchService

    db = create_session()
    try:
        db.add(User(email="s@example.com", username="searchuser", hashed_password=hash_password("Password1234!x")))
        db.commit()
        uid = db.query(User).filter(User.email == "s@example.com").first().id
    finally:
        db.close()
    db = create_session()
    try:
        run = asyncio.run(PersonalizedSearchService(db).run_for_user(uid))
        assert run.status == "cancelled", run.status
        assert "paused" in (run.error_message or "").lower()
    finally:
        db.close()
        # Hygiene: leave no pause behind for later tests in the process.
        c.post(
            "/api/admin/v1/platform/pauses",
            json={"scope": "ingestion", "paused": False},
            headers=h,
        )


def test_pause_blocks_submission():
    from src.admin.pauses import PauseActive, set_pause_db
    from src.application.service import ApplicationService

    db = create_session()
    try:
        u = User(email="p@example.com", username="pauseuser", hashed_password=hash_password("Password1234!x"))
        db.add(u)
        db.flush()
        db.add(Job(title="T", company_name="C", url="http://x/y", source="test"))
        db.flush()
        job = db.query(Job).filter(Job.url == "http://x/y").first()
        app_row = Application(job_id=job.id, user_id=u.id, status=ApplicationStatus.APPROVED)
        db.add(app_row)
        db.commit()
        # Durable row (as the admin endpoint writes), not process memory.
        set_pause_db(db, "submissions", True, reason="test", actor="test")
        svc = ApplicationService(db, user_id=u.id)
        try:
            svc.submit(app_row.id)
            raise AssertionError("submit must raise while paused")
        except PauseActive:
            pass
    finally:
        try:
            set_pause_db(db, "submissions", False)
        except Exception:
            pass
        db.close()
