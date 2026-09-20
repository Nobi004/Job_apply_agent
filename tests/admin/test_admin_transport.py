"""Delivery transport RED: real content, outcome-driven status."""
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


def _staff(c):
    provision_owner()
    r = c.post("/api/admin/v1/auth/login", json={"email": "owner@example.com", "password": "OwnerPass1234!x"})
    return r.json()["access_token"]


def test_scheduled_run_delivers_real_report():
    c = _client()
    t = _staff(c)
    h = {"Authorization": f"Bearer {t}"}
    # Seed one customer so the generated report is non-trivial.
    c.post("/auth/register", json={"email": "rpt@example.com", "username": "rptuser", "password": "Password1234!x"})
    sid = c.post("/api/admin/v1/report-schedules", json={"report": "users", "cadence": "weekly"}, headers=h).json()["id"]
    c.post("/api/admin/v1/report-schedules/{sid}/recipients".replace("{sid}", str(sid)), json={"email": "owner@example.com"}, headers=h)
    run = c.post(f"/api/admin/v1/report-schedules/{sid}/run", headers=h)
    assert run.status_code == 202, run.text
    body = run.json()
    assert body["delivery_id"]
    dl = c.get(f"/api/admin/v1/deliveries/{body['delivery_id']}", headers=h)
    assert dl.status_code == 200, dl.text
    payload = dl.json()
    # Honest manual-download semantics: never sent/delivered without transport.
    assert payload["status"] == "ready_for_download", payload
    assert payload["row_count"] >= 1
    assert "email_masked" in payload["preview"]
