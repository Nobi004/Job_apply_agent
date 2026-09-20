"""Export job + cases tests."""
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


def test_export_create_then_download_with_reauth():
    c = _client()
    t = _staff(c)
    h = {"Authorization": f"Bearer {t}"}
    created = c.post("/api/admin/v1/exports", json={"report": "users", "format": "csv"}, headers=h)
    assert created.status_code == 202, created.text
    jid = created.json()["id"]
    dl = c.get(f"/api/admin/v1/exports/{jid}/download", headers=h)
    assert dl.status_code == 200
    assert "checksum" in dl.json()
    # Revoked session cannot download (re-auth at download).
    c.post("/api/admin/v1/auth/logout", headers=h)
    denied = c.get(f"/api/admin/v1/exports/{jid}/download", headers=h)
    assert denied.status_code == 401


def test_cases_flow():
    c = _client()
    t = _staff(c)
    h = {"Authorization": f"Bearer {t}"}
    created = c.post("/api/admin/v1/cases", json={"user_id": 1, "category": "quota_dispute", "summary": "test"}, headers=h)
    assert created.status_code == 201
    cid = created.json()["id"]
    ev = c.post(f"/api/admin/v1/cases/{cid}/events", json={"kind": "note", "body": "investigating"}, headers=h)
    assert ev.status_code == 201
    listed = c.get("/api/admin/v1/cases", headers=h)
    assert listed.status_code == 200
    assert any(i["id"] == cid for i in listed.json()["items"])
