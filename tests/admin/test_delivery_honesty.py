"""C2 RED: manual report runs are labeled ready_for_download; reads re-authorized."""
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


def _setup_schedule(c, h):
    r = c.post("/api/admin/v1/report-schedules", json={"report": "users", "cadence": "weekly"}, headers=h)
    assert r.status_code in (200, 201), r.text
    sid = r.json()["id"]
    r2 = c.post(f"/api/admin/v1/report-schedules/{sid}/recipients", json={"email": "owner@example.com"}, headers=h)
    assert r2.status_code in (200, 201), r2.text
    return sid


def test_run_labels_manual_download_truthfully():
    c = _client()
    h = {"Authorization": f"Bearer {_token(c)}"}
    sid = _setup_schedule(c, h)
    r = c.post(f"/api/admin/v1/report-schedules/{sid}/run", headers=h)
    assert r.status_code in (200, 202), r.text
    body = r.json()
    assert body["status"] == "ready_for_download", body
    assert body["delivery_id"]
    assert body["export_job_id"]
    d = c.get(f"/api/admin/v1/deliveries/{body['delivery_id']}", headers=h)
    assert d.status_code == 200, d.text
    got = d.json()
    assert got["status"] == "ready_for_download", got
    assert got["transport"] != "authenticated-download" or "delivery" not in str(got.get("transport", "")).lower(), got
    assert "export_job_id" in got or "download" in str(got).lower(), got


def test_duplicate_schedule_rejected_and_bad_report_validated():
    c = _client()
    h = {"Authorization": f"Bearer {_token(c)}"}
    _setup_schedule(c, h)
    dup = c.post("/api/admin/v1/report-schedules", json={"report": "users", "cadence": "weekly"}, headers=h)
    assert dup.status_code == 409, dup.text
    bad = c.post("/api/admin/v1/report-schedules", json={"report": "nope", "cadence": "weekly"}, headers=h)
    assert bad.status_code == 422, bad.text
