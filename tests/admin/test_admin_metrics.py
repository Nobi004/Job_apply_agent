"""Metrics registry RED: versioned definitions + computed results with coverage."""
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


def test_metric_registry_and_compute():
    c = _client()
    t = _staff(c)
    h = {"Authorization": f"Bearer {t}"}
    reg = c.get("/api/admin/v1/metrics", headers=h)
    assert reg.status_code == 200, reg.text
    assert any(m["id"] == "activation" for m in reg.json()["metrics"])
    r = c.get("/api/admin/v1/metrics/activation", headers=h)
    assert r.status_code == 200, r.text
    body = r.json()
    assert "numerator" in body and "denominator" in body
    assert "coverage" in body and "freshness" in body
