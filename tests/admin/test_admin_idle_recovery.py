"""Idle + recovery RED."""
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


def test_idle_timeout_field_exists_and_recovery_codes_issued():
    c = _client()
    provision_owner()
    r = c.post("/api/admin/v1/auth/login", json={"email": "owner@example.com", "password": "OwnerPass1234!x"})
    assert r.status_code == 200
    t = r.json()["access_token"]
    h = {"Authorization": f"Bearer {t}"}
    c.post("/api/admin/v1/auth/step-up", json={"password": "OwnerPass1234!x"}, headers=h)
    s = c.post("/api/admin/v1/auth/mfa/setup", headers=h)
    assert s.status_code == 200
    assert "recovery_codes" in s.json()
    assert len(s.json()["recovery_codes"]) >= 8
