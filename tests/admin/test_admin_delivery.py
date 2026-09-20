"""Delivery RED: allowlist, owner re-auth, deprovision disables."""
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


def test_schedule_recipients_and_guarded_run():
    c = _client()
    t = _staff(c)
    h = {"Authorization": f"Bearer {t}"}
    s = c.post("/api/admin/v1/report-schedules", json={"report": "users", "cadence": "weekly"}, headers=h)
    assert s.status_code == 201, s.text
    sid = s.json()["id"]
    # Arbitrary address rejected; only allowlisted staff-domain recipient accepted.
    bad = c.post(f"/api/admin/v1/report-schedules/{sid}/recipients", json={"email": "anyone@random.com"}, headers=h)
    assert bad.status_code in (400, 422)
    ok = c.post(f"/api/admin/v1/report-schedules/{sid}/recipients", json={"email": "owner@example.com"}, headers=h)
    assert ok.status_code in (200, 201), ok.text
    run = c.post(f"/api/admin/v1/report-schedules/{sid}/run", headers=h)
    assert run.status_code == 202, run.text
    assert "delivery_id" in run.json()


def test_saved_views_crud():
    c = _client()
    t = _staff(c)
    h = {"Authorization": f"Bearer {t}"}
    created = c.post("/api/admin/v1/views", json={"scope": "users", "name": "blocked-paid", "filters": {"plan": "pro"}}, headers=h)
    assert created.status_code == 201, created.text
    listed = c.get("/api/admin/v1/views?scope=users", headers=h)
    assert listed.status_code == 200
    assert any(v["name"] == "blocked-paid" for v in listed.json()["items"])
