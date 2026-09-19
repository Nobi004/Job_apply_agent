"""F09: unified audit on sensitive mutations; export works under FK enforcement."""
from fastapi.testclient import TestClient

from src.api.main import app
from src.db import create_session, get_engine
from src.models.base import Base
from src.models.user import AuditLog

from .helpers import provision_owner


def _client():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return TestClient(app)


def _token(c):
    provision_owner()
    r = c.post("/api/admin/v1/auth/login", json={"email": "owner@example.com", "password": "OwnerPass1234!x"})
    assert r.status_code == 200
    return r.json()["access_token"]


def test_export_download_under_fk_enforcement():
    import sqlalchemy as sa

    c = _client()
    t = _token(c)
    h = {"Authorization": f"Bearer {t}"}
    # Enforce FKs like PostgreSQL does.
    engine = get_engine()
    with engine.connect() as conn:
        conn.execute(sa.text("PRAGMA foreign_keys=ON"))
    created = c.post("/api/admin/v1/exports", json={"report": "users", "format": "csv"}, headers=h)
    assert created.status_code == 202, created.text
    dl = c.get(f"/api/admin/v1/exports/{created.json()['id']}/download", headers=h)
    assert dl.status_code == 200, dl.text
    db = create_session()
    try:
        row = db.query(AuditLog).filter(AuditLog.action == "admin.export_download").first()
        assert row is not None
        assert "staff:1" in (row.details or "") or "staff" in (row.resource or "")
    finally:
        db.close()


def test_sensitive_mutations_write_audit():
    from src.auth import hash_password
    from src.models.user import User

    c = _client()
    db = create_session()
    try:
        db.add(User(email="audit@example.com", username="audituser", hashed_password=hash_password("Password1234!x")))
        db.commit()
    finally:
        db.close()
    t = _token(c)
    h = {"Authorization": f"Bearer {t}"}
    c.post("/api/admin/v1/auth/step-up", json={"password": "OwnerPass1234!x"}, headers=h)
    c.post("/api/admin/v1/platform/pauses", json={"scope": "submissions", "paused": True, "reason": "test"}, headers=h)
    c.post("/api/admin/v1/cases", json={"user_id": 1, "summary": "x"}, headers=h)
    db = create_session()
    try:
        actions = {a.action for a in db.query(AuditLog).all()}
    finally:
        db.close()
    assert "admin.step_up" in actions
    assert "admin.pause" in actions
    assert "admin.case_created" in actions
