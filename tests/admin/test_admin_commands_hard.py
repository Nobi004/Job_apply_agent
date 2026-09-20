"""F08: typed commands fail safely on invalid/stale/revoked/duplicate input."""
from fastapi.testclient import TestClient

from src.api.main import app
from src.auth import hash_password
from src.db import create_session, get_engine
from src.models.admin import AdminPrincipal
from src.models.base import Base
from src.models.user import User

from .helpers import provision_owner


def _customer(user_id_holder=None):
    db = create_session()
    try:
        u = User(email="cust@example.com", username="cust1", hashed_password=hash_password("Password1234!x"))
        db.add(u)
        db.commit()
        db.refresh(u)
        return u.id
    finally:
        db.close()


def _client():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return TestClient(app)


def _stepped(c, token):
    s = c.post(
        "/api/admin/v1/auth/step-up",
        json={"password": "OwnerPass1234!x"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert s.status_code == 200, s.text
    return token


def _token(c):
    provision_owner()
    r = c.post("/api/admin/v1/auth/login", json={"email": "owner@example.com", "password": "OwnerPass1234!x"})
    assert r.status_code == 200
    return _stepped(c, r.json()["access_token"])


def _second_owner(c):
    from src.auth import hash_password

    db = create_session()
    try:
        db.add(AdminPrincipal(email="owner2@example.com", hashed_password=hash_password("OwnerPass1234!x"), roles="owner"))
        db.commit()
    finally:
        db.close()
    r = c.post("/api/admin/v1/auth/login", json={"email": "owner2@example.com", "password": "OwnerPass1234!x"})
    assert r.status_code == 200
    t2 = r.json()["access_token"]
    s = c.post(
        "/api/admin/v1/auth/step-up",
        json={"password": "OwnerPass1234!x"},
        headers={"Authorization": f"Bearer {t2}"},
    )
    assert s.status_code == 200, s.text
    return t2


def test_negative_units_rejected():
    c = _client()
    h = {"Authorization": f"Bearer {_token(c)}"}
    r = c.post(
        "/api/admin/v1/commands",
        json={"command_type": "usage.compensate", "target": {"user_id": 1}, "payload": {"meter": "resume.generated", "units": -100}, "reason_code": "X", "idempotency_key": "neg-1"},
        headers=h,
    )
    assert r.status_code == 422, r.text


def test_unsupported_command_fails_explicitly():
    c = _client()
    h = {"Authorization": f"Bearer {_token(c)}"}
    r = c.post(
        "/api/admin/v1/commands",
        json={"command_type": "staff.revoke", "target": {}, "payload": {}, "reason_code": "X", "idempotency_key": "un-1"},
        headers=h,
    )
    assert r.status_code in (422, 501), r.text
    assert "executed" not in r.text or "true" not in r.text


def test_deactivated_requester_cannot_execute_via_approval():
    c = _client()
    uid = _customer()
    t1 = _token(c)
    h1 = {"Authorization": f"Bearer {t1}"}
    # Big compensation needs approval (over auto-cap 5).
    created = c.post(
        "/api/admin/v1/commands",
        json={"command_type": "usage.compensate", "target": {"user_id": uid}, "payload": {"meter": "resume.generated", "units": 50}, "reason_code": "X", "idempotency_key": "deact-1"},
        headers=h1,
    )
    assert created.status_code == 202, created.text
    cid = created.json()["id"]
    # Deactivate requester, then approve as second owner: must fail.
    db = create_session()
    try:
        db.query(AdminPrincipal).filter(AdminPrincipal.email == "owner@example.com").update({"is_active": False})
        db.commit()
    finally:
        db.close()
    t2 = _second_owner(c)
    r = c.post(f"/api/admin/v1/approvals/{cid}/decisions", json={"approve": True}, headers={"Authorization": f"Bearer {t2}"})
    assert r.status_code in (403, 409), r.text
    # And the command must not be executed.
    got = c.get(f"/api/admin/v1/commands/{cid}", headers={"Authorization": f"Bearer {t2}"})
    assert got.json()["status"] != "executed"


def test_command_status_requires_permission():
    c = _client()
    uid = _customer()
    t = _token(c)
    h = {"Authorization": f"Bearer {t}"}
    created = c.post(
        "/api/admin/v1/commands",
        json={"command_type": "usage.compensate", "target": {"user_id": uid}, "payload": {"meter": "resume.generated", "units": 1}, "reason_code": "X", "idempotency_key": "perm-1"},
        headers=h,
    )
    cid = created.json()["id"]
    # Auditor role has audit.read only: must be denied.
    from src.auth import hash_password

    db = create_session()
    try:
        db.add(AdminPrincipal(email="aud@example.com", hashed_password=hash_password("OwnerPass1234!x"), roles="auditor"))
        db.commit()
    finally:
        db.close()
    ta = c.post("/api/admin/v1/auth/login", json={"email": "aud@example.com", "password": "OwnerPass1234!x"}).json()["access_token"]
    r = c.get(f"/api/admin/v1/commands/{cid}", headers={"Authorization": f"Bearer {ta}"})
    assert r.status_code == 403, r.text
