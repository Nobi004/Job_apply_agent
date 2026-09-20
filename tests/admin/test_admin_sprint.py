"""Admin narrow-sprint RED tests (TDD)."""
from fastapi.testclient import TestClient

from src.api.main import app
from .helpers import provision_owner
from src.db import create_session, get_engine
from src.models.base import Base


def _client():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return TestClient(app)


def test_customer_token_cannot_call_admin_users():
    c = _client()
    # No staff session; customer-style bearer must be denied (401/403/404), never 200.
    r = c.get("/api/admin/v1/users", headers={"Authorization": "Bearer customer-token"})
    assert r.status_code in (401, 403, 404)
    # And the deny path must prove the route exists behind auth (not open 500).
    assert r.status_code != 500


def test_staff_login_then_masked_directory():
    c = _client()
    # Explicit synthetic fixture (no bootstrap loophole); then masked directory.
    provision_owner()
    r = c.post(
        "/api/admin/v1/auth/login",
        json={"email": "owner@example.com", "password": "OwnerPass1234!x"},
    )
    assert r.status_code == 200, r.text
    token = r.json()["access_token"]
    u = c.get(
        "/api/admin/v1/users",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert u.status_code == 200, u.text
    body = u.json()
    assert "items" in body
    for item in body["items"]:
        # Masked by default: no full password hash / raw contact dump.
        assert "hashed_password" not in item
        assert "smtp_password" not in item.lower()
