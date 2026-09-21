"""MFA RED: enable TOTP, login requires code, reveal needs step-up."""
from fastapi.testclient import TestClient

from src.api.main import app
from .helpers import provision_owner
from src.db import get_engine
from src.models.base import Base


def _client():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return TestClient(app)


def _staff(c):
    provision_owner()
    r = c.post("/api/admin/v1/auth/login", json={"email": "owner@example.com", "password": "OwnerPass1234!x"})
    assert r.status_code == 200
    return r.json()["access_token"]


def test_mfa_setup_enable_and_login_gate():
    c = _client()
    t = _staff(c)
    h = {"Authorization": f"Bearer {t}"}
    # MFA setup requires a fresh step-up first.
    assert c.post("/api/admin/v1/auth/mfa/setup", headers=h).status_code == 428
    assert c.post("/api/admin/v1/auth/step-up", json={"password": "OwnerPass1234!x"}, headers=h).status_code == 200
    s = c.post("/api/admin/v1/auth/mfa/setup", headers=h)
    assert s.status_code == 200, s.text
    secret = s.json()["secret"]
    # Compute current TOTP via server helper endpoint? Use verify directly with wrong code first.
    bad = c.post("/api/admin/v1/auth/mfa/enable", json={"code": "000000"}, headers=h)
    assert bad.status_code in (400, 401)
    assert secret


def test_reveal_requires_step_up():
    c = _client()
    t = _staff(c)
    h = {"Authorization": f"Bearer {t}"}
    r = c.post("/api/admin/v1/users/1/reveal", json={"fields": ["email"]}, headers=h)
    # Without step-up, must deny or require step-up (401/403/404), never 200 with raw email.
    assert r.status_code in (401, 403, 404, 428)


def test_full_mfa_lifecycle_login_gate_and_recovery():
    from src.admin.totp import current_code

    c = _client()
    t = _staff(c)
    h = {"Authorization": f"Bearer {t}"}
    c.post("/api/admin/v1/auth/step-up", json={"password": "OwnerPass1234!x"}, headers=h)
    setup = c.post("/api/admin/v1/auth/mfa/setup", headers=h).json()
    secret = setup["secret"]
    codes = setup["recovery_codes"]
    # Active factor keeps working until the pending secret is verified: login OK.
    assert c.post("/api/admin/v1/auth/login", json={"email": "owner@example.com", "password": "OwnerPass1234!x"}).status_code == 200
    assert c.post("/api/admin/v1/auth/mfa/enable", json={"code": current_code(secret)}, headers=h).status_code == 200
    # Now password-only login is rejected.
    assert c.post("/api/admin/v1/auth/login", json={"email": "owner@example.com", "password": "OwnerPass1234!x"}).status_code == 401
    assert c.post(
        "/api/admin/v1/auth/login",
        json={"email": "owner@example.com", "password": "OwnerPass1234!x", "totp_code": current_code(secret)},
    ).status_code == 200
    # Recovery resets MFA and revokes the old session.
    rec = c.post(
        "/api/admin/v1/auth/mfa/recover",
        json={"email": "owner@example.com", "password": "OwnerPass1234!x", "recovery_code": codes[0]},
    )
    assert rec.status_code == 200, rec.text
    assert c.get("/api/admin/v1/users", headers=h).status_code == 401
    assert c.post("/api/admin/v1/auth/login", json={"email": "owner@example.com", "password": "OwnerPass1234!x"}).status_code == 200
