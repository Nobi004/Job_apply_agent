"""Tail RED: outbox dedupe, quality quarantine, cohort count."""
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


def test_outbox_publish_dedupe():
    c = _client()
    t = _staff(c)
    h = {"Authorization": f"Bearer {t}"}
    p1 = c.post("/api/admin/v1/outbox/publish", json={"event_id": "evt-1", "event_name": "resume.completed", "payload": {}}, headers=h)
    assert p1.status_code in (200, 201), p1.text
    p2 = c.post("/api/admin/v1/outbox/publish", json={"event_id": "evt-1", "event_name": "resume.completed", "payload": {}}, headers=h)
    assert p2.status_code in (200, 201)
    assert p2.json()["deduplicated"] is True


def test_quality_quarantine_flow():
    c = _client()
    t = _staff(c)
    h = {"Authorization": f"Bearer {t}"}
    f = c.post("/api/admin/v1/quality/findings", json={"dimension": "factual_fidelity", "severity": "high", "detail": "unsupported claim"}, headers=h)
    assert f.status_code == 201, f.text
    fid = f.json()["id"]
    q = c.post(f"/api/admin/v1/quality/findings/{fid}/quarantine", headers=h)
    assert q.status_code == 200
    assert q.json()["status"] == "quarantined"


def test_cohort_evaluation():
    c = _client()
    t = _staff(c)
    h = {"Authorization": f"Bearer {t}"}
    s = c.post("/api/admin/v1/cohorts", json={"name": "paid-no-result", "rule": {"min_zero_match_streak": 3}}, headers=h)
    assert s.status_code == 201, s.text
    e = c.get(f"/api/admin/v1/cohorts/{s.json()['id']}/evaluate", headers=h)
    assert e.status_code == 200
    assert "count" in e.json()
