"""F03: revoked staff must not replay cached privileged responses."""
from fastapi.testclient import TestClient

from src.api.main import app
from src.db import get_engine
from src.models.base import Base

from .helpers import provision_owner


class FakeRedis:
    def __init__(self):
        self.store = {}

    def get(self, key):
        v = self.store.get(key)
        return v.encode() if isinstance(v, str) else v

    def setex(self, key, ttl, value):
        self.store[key] = value if isinstance(value, str) else value.decode()


def _client():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return TestClient(app)


def test_revoked_session_replay_denied():
    c = _client()
    # Fake Redis active for the whole session so middleware caching engages.
    prior = getattr(c.app.state, "redis", None)
    c.app.state.redis = FakeRedis()
    try:
        provision_owner()
        r = c.post("/api/admin/v1/auth/login", json={"email": "owner@example.com", "password": "OwnerPass1234!x"})
        token = r.json()["access_token"]
        h = {"Authorization": f"Bearer {token}", "Idempotency-Key": "replay-key-1"}
        first = c.post("/api/admin/v1/cases", json={"user_id": 1, "summary": "x"}, headers=h)
        assert first.status_code == 201, first.text
        c.post("/api/admin/v1/auth/logout", headers={"Authorization": f"Bearer {token}"})
        replay = c.post("/api/admin/v1/cases", json={"user_id": 1, "summary": "x"}, headers=h)
        assert replay.status_code == 401, replay.text
    finally:
        c.app.state.redis = prior


def test_auth_paths_are_not_response_cached():
    c = _client()
    prior = getattr(c.app.state, "redis", None)
    c.app.state.redis = FakeRedis()
    try:
        provision_owner()
        h = {"Idempotency-Key": "login-key-1"}
        body = {"email": "owner@example.com", "password": "OwnerPass1234!x"}
        first = c.post("/api/admin/v1/auth/login", json=body, headers=h)
        assert first.status_code == 200, first.text
        # A second login with the same key must execute (new token), never replay.
        second = c.post("/api/admin/v1/auth/login", json=body, headers=h)
        assert second.status_code == 200, second.text
        assert second.json()["access_token"] != first.json()["access_token"]
    finally:
        c.app.state.redis = prior
