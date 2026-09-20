"""Commands RED: preview + idempotent create + approval gate."""
from fastapi.testclient import TestClient

from src.api.main import app
from src.auth import hash_password
from .helpers import provision_owner
from src.db import create_session, get_engine
from src.models.base import Base
from src.models.user import User


def _client():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return TestClient(app)


def _staff(c):
    provision_owner()
    r = c.post("/api/admin/v1/auth/login", json={"email": "owner@example.com", "password": "OwnerPass1234!x"})
    assert r.status_code == 200
    t = r.json()["access_token"]
    s = c.post(
        "/api/admin/v1/auth/step-up",
        json={"password": "OwnerPass1234!x"},
        headers={"Authorization": f"Bearer {t}"},
    )
    assert s.status_code == 200, s.text
    return t


def _customer():
    db = create_session()
    try:
        u = User(email="cust@example.com", username="cust1", hashed_password=hash_password("Password1234!x"))
        db.add(u)
        db.commit()
        db.refresh(u)
        return u.id
    finally:
        db.close()


def test_command_preview_and_idempotent_create():
    c = _client()
    uid = _customer()
    t = _staff(c)
    h = {"Authorization": f"Bearer {t}"}
    payload = {
        "command_type": "usage.compensate",
        "target": {"user_id": uid},
        "payload": {"meter": "resume.generated", "units": 1},
        "reason_code": "DUPLICATE_DEBIT",
        "idempotency_key": "test-key-001",
    }
    p = c.post("/api/admin/v1/commands/preview", json=payload, headers=h)
    assert p.status_code == 200, p.text
    c1 = c.post("/api/admin/v1/commands", json=payload, headers=h)
    assert c1.status_code in (200, 202), c1.text
    c2 = c.post("/api/admin/v1/commands", json=payload, headers=h)
    assert c2.status_code in (200, 202)
    assert c1.json()["id"] == c2.json()["id"]


def test_changed_payload_invalidates_approval():
    c = _client()
    uid = _customer()
    t = _staff(c)
    h = {"Authorization": f"Bearer {t}"}
    base = {
        "command_type": "usage.compensate",
        "target": {"user_id": uid},
        "payload": {"meter": "resume.generated", "units": 1},
        "reason_code": "DUPLICATE_DEBIT",
        "idempotency_key": "test-key-002",
    }
    created = c.post("/api/admin/v1/commands", json=base, headers=h).json()
    # Tampered payload with same idempotency key must conflict, not silently approve.
    tampered = dict(base)
    tampered["payload"] = {"meter": "resume.generated", "units": 99}
    r = c.post("/api/admin/v1/commands", json=tampered, headers=h)
    assert r.status_code == 409
