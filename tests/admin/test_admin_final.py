"""Final RED: experiments, retention purge, restore replay."""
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


def test_experiment_lifecycle():
    c = _client()
    t = _staff(c)
    h = {"Authorization": f"Bearer {t}"}
    created = c.post("/api/admin/v1/experiments", json={"name": "ranking-exp", "primary_metric": "activation", "variants": ["a", "b"]}, headers=h)
    assert created.status_code == 201, created.text
    eid = created.json()["id"]
    exp = c.post(f"/api/admin/v1/experiments/{eid}/expose", json={"unit": "user:7"}, headers=h)
    assert exp.status_code == 200
    assert exp.json()["variant"] in ("a", "b")
    res = c.get(f"/api/admin/v1/experiments/{eid}/results", headers=h)
    assert res.status_code == 200
    assert res.json()["exposures"] >= 1


def test_retention_and_replay():
    c = _client()
    t = _staff(c)
    h = {"Authorization": f"Bearer {t}"}
    run = c.post("/api/admin/v1/privacy/retention/run", headers=h)
    assert run.status_code == 200, run.text
    assert "purged_exports" in run.json()
    replay = c.post("/api/admin/v1/privacy/replay", headers=h)
    assert replay.status_code == 200
    assert "removed" in replay.json()
