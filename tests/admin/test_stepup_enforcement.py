"""B1 RED: high-impact admin writes require fresh step-up (428)."""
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
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def test_pause_requires_step_up():
    c = _client()
    t = _token(c)
    h = {"Authorization": f"Bearer {t}"}
    r = c.post("/api/admin/v1/platform/pauses", json={"scope": "generation", "paused": True}, headers=h)
    assert r.status_code == 428, f"expected 428, got {r.status_code}: {r.text}"
    s = c.post("/api/admin/v1/auth/step-up", json={"password": "OwnerPass1234!x"}, headers=h)
    assert s.status_code == 200, s.text
    r2 = c.post("/api/admin/v1/platform/pauses", json={"scope": "generation", "paused": True}, headers=h)
    assert r2.status_code == 200, r2.text
    c.post("/api/admin/v1/platform/pauses", json={"scope": "generation", "paused": False}, headers=h)
