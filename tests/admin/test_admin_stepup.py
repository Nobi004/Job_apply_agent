"""F04: session-bound step-up, gated MFA reconfig, recovery revokes sessions."""
from fastapi.testclient import TestClient

from src.api.main import app
from src.db import get_engine
from src.models.base import Base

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


def test_empty_step_up_fails():
    c = _client()
    t = _token(c)
    r = c.post("/api/admin/v1/auth/step-up", json={}, headers={"Authorization": f"Bearer {t}"})
    assert r.status_code == 401, r.text


def test_mfa_setup_requires_fresh_step_up():
    c = _client()
    t = _token(c)
    r = c.post("/api/admin/v1/auth/mfa/setup", headers={"Authorization": f"Bearer {t}"})
    assert r.status_code in (401, 428), r.text


def test_step_up_then_reveal_succeeds():
    c = _client()
    t = _token(c)
    h = {"Authorization": f"Bearer {t}"}
    s = c.post("/api/admin/v1/auth/step-up", json={"password": "OwnerPass1234!x"}, headers=h)
    assert s.status_code == 200, s.text
    # Need a user to reveal; create via customer register.
    c.post(
        "/auth/register",
        json={"email": "u@example.com", "username": "stepupuser", "password": "Password1234!x"},
    )
    r = c.post("/api/admin/v1/users/1/reveal", json={"fields": ["email"]}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["email"] == "u@example.com"
