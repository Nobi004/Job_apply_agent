"""A4 RED: stale approval rejected; audit failure rolls back local effect."""
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.api.main import app
from src.auth import hash_password
from src.db import create_session, get_engine
from src.models.admin_ops import UsageOperation
from src.models.base import Base
from src.models.user import User

from .helpers import provision_owner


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


def _staff(c):
    provision_owner()
    r = c.post("/api/admin/v1/auth/login", json={"email": "owner@example.com", "password": "OwnerPass1234!x"})
    assert r.status_code == 200, r.text
    return _stepped(c, r.json()["access_token"])


def _customer():
    db = create_session()
    try:
        u = User(email="atom@example.com", username="atom1", hashed_password=hash_password("Password1234!x"))
        db.add(u)
        db.commit()
        db.refresh(u)
        return u.id
    finally:
        db.close()


def _second_staff(c):
    from src.auth import hash_password as _hp
    from src.models.admin import AdminPrincipal

    db = create_session()
    try:
        if not db.query(AdminPrincipal).filter(AdminPrincipal.email == "owner2@example.com").first():
            db.add(AdminPrincipal(email="owner2@example.com", hashed_password=_hp("OwnerPass1234!x"), roles="owner"))
            db.commit()
    finally:
        db.close()
    r = c.post("/api/admin/v1/auth/login", json={"email": "owner2@example.com", "password": "OwnerPass1234!x"})
    assert r.status_code == 200, r.text
    return _stepped(c, r.json()["access_token"])


def test_stale_approval_rejected():
    c = _client()
    uid = _customer()
    t = _staff(c)
    h = {"Authorization": f"Bearer {t}"}
    # 6 units > auto-approve cap 5 -> pending
    payload = {
        "command_type": "usage.compensate",
        "target": {"user_id": uid},
        "payload": {"meter": "resume.generated", "units": 6},
        "reason_code": "SUPPORT_CASE",
        "idempotency_key": "stale-key-1",
    }
    created = c.post("/api/admin/v1/commands", json=payload, headers=h)
    assert created.status_code in (200, 202), created.text
    cid = created.json()["id"]
    # Intervening ledger change (customer uses 1 unit)
    db = create_session()
    try:
        from src.admin import usage

        usage.reserve(db, user_id=uid, meter="resume.generated", operation_key="intervene-1", units=1, allowance=9999)
        usage.consume(db, "intervene-1")
    finally:
        db.close()
    t2 = _second_staff(c)
    h2 = {"Authorization": f"Bearer {t2}"}
    r = c.post(f"/api/admin/v1/approvals/{cid}/decisions", json={"approve": True, "reason": "ok"}, headers=h2)
    assert r.status_code == 409, f"expected stale 409, got {r.status_code}: {r.text}"


def test_audit_failure_rolls_back_effect():
    c = _client()
    uid = _customer()
    t = _staff(c)
    h = {"Authorization": f"Bearer {t}"}
    payload = {
        "command_type": "usage.compensate",
        "target": {"user_id": uid},
        "payload": {"meter": "resume.generated", "units": 1},
        "reason_code": "SUPPORT_CASE",
        "idempotency_key": "audit-fail-1",
    }
    with patch("src.api.routes.admin.audit_event", side_effect=RuntimeError("audit down")):
        r = c.post("/api/admin/v1/commands", json=payload, headers=h)
    # Either the request fails, or it succeeds but without a committed effect.
    db = create_session()
    try:
        ops = db.query(UsageOperation).filter(UsageOperation.operation_key.like("compensate:%audit-fail-1%")).all()
        assert len(ops) == 0, f"audit failure left committed effect: {ops}"
    finally:
        db.close()
