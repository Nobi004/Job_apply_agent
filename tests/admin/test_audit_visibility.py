"""B3 RED: audit API exposes staff actor/result and filters before pagination."""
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
    t = r.json()["access_token"]
    c.post(
        "/api/admin/v1/auth/step-up",
        json={"password": "OwnerPass1234!x"},
        headers={"Authorization": f"Bearer {t}"},
    )
    return t


def test_audit_exposes_actor_and_result():
    c = _client()
    t = _token(c)
    h = {"Authorization": f"Bearer {t}"}
    c.post("/api/admin/v1/platform/pauses", json={"scope": "generation", "paused": True}, headers=h)
    c.post("/api/admin/v1/platform/pauses", json={"scope": "generation", "paused": False}, headers=h)
    r = c.get("/api/admin/v1/audit-events?limit=50", headers=h)
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    pauses = [i for i in items if i["action"] == "admin.pause"]
    assert pauses, items
    assert pauses[0].get("actor", "").startswith("staff:"), pauses[0]
    assert pauses[0].get("result") in ("paused", "resumed"), pauses[0]
    assert "resource" in pauses[0], pauses[0]


def test_actor_filter_matches_staff_actor():
    c = _client()
    t = _token(c)
    h = {"Authorization": f"Bearer {t}"}
    c.post("/api/admin/v1/platform/pauses", json={"scope": "generation", "paused": True}, headers=h)
    c.post("/api/admin/v1/platform/pauses", json={"scope": "generation", "paused": False}, headers=h)
    me = c.get("/api/admin/v1/audit-events?limit=50", headers=h).json()["items"]
    actor = next(i["actor"] for i in me if i["action"] == "admin.pause")
    r = c.get(f"/api/admin/v1/audit-events?limit=50&actor={actor}", headers=h)
    assert r.status_code == 200, r.text
    got = r.json()["items"]
    assert got and all(g["actor"] == actor for g in got), got
