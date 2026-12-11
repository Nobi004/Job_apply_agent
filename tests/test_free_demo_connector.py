"""Connector (ChatGPT/Claude) availability on the Azure free demo entrypoint."""

import os
import secrets
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.api import free_demo
from src.api.deps import get_db
from src.models.base import Base
from src.models.oauth import OAuthClient

DEMO_PASSWORD = secrets.token_urlsafe(24)


def _make_client(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    monkeypatch.setenv("FREE_DEMO", "true")
    monkeypatch.setenv("FREE_DEMO_PASSWORD", DEMO_PASSWORD)
    monkeypatch.setenv("DATABASE_URL", "sqlite:////home/careeros-demo/demo.db")
    monkeypatch.setattr(free_demo, "init_models", lambda: None)
    monkeypatch.setattr(free_demo, "create_session", sessionmaker(bind=engine))

    def database():
        with sessionmaker(bind=engine)() as session:
            yield session
            session.commit()

    free_demo.app.dependency_overrides[get_db] = database
    try:
        with patch.object(os, "makedirs"), TestClient(free_demo.app) as api:
            yield api, engine
    finally:
        free_demo.app.dependency_overrides.clear()
        engine.dispose()


def test_demo_seeds_connector_clients(monkeypatch):
    for api, engine in _make_client(monkeypatch):
        with sessionmaker(bind=engine)() as db:
            names = sorted(c.name for c in db.query(OAuthClient).all())
        assert names == ["chatgpt", "claude"]


def test_demo_serves_gpt_schema(monkeypatch):
    for api, engine in _make_client(monkeypatch):
        r = api.get("/gpt-schema.json")
        assert r.status_code == 200
        assert len(r.json()["paths"]) == 11


def test_demo_token_endpoint_reachable_but_validates(monkeypatch):
    for api, engine in _make_client(monkeypatch):
        # Well-formed verifier + bogus code: must fail as invalid_grant
        # (proves the endpoint validates, not 401 auth / 403 catch-all).
        r = api.post(
            "/integrations/token",
            data={
                "grant_type": "authorization_code",
                "code": "bogus",
                "code_verifier": "b" * 43,
            },
        )
        assert r.status_code == 400  # not 401 from auth, not 403 from catch-all
        assert r.json()["detail"]["error"] == "invalid_grant"


def test_demo_anonymous_authorize_redirects_to_login(monkeypatch):
    for api, engine in _make_client(monkeypatch):
        r = api.get(
            "/integrations/authorize",
            params={"response_type": "code", "client_id": "chatgpt", "scope": "ats:scan"},
            follow_redirects=False,
        )
        assert r.status_code == 302
        assert "/login?next=" in r.headers["location"]


def test_demo_shared_account_cannot_authorize_connector(monkeypatch):
    for api, engine in _make_client(monkeypatch):
        login = api.post("/auth/login", json={"email": "demo@example.com", "password": DEMO_PASSWORD})
        assert login.status_code == 200
        token = login.json()["access_token"]
        r = api.get(
            "/integrations/authorize",
            params={"response_type": "code", "client_id": "chatgpt", "scope": "ats:scan"},
            headers={"Authorization": f"Bearer {token}"},
            follow_redirects=False,
        )
        assert r.status_code == 403
        assert "read-only" in r.text


def test_demo_tool_route_requires_bearer_and_returns_oauth_error(monkeypatch):
    for api, engine in _make_client(monkeypatch):
        r = api.post("/integrations/scan_resume", json={"resume_text": "x"})
        assert r.status_code == 401
        body = r.json()
        assert body["error"] == "invalid_request"
        assert "Bearer" in body["error_description"]


def test_demo_serves_mcp_discovery(monkeypatch):
    for api, engine in _make_client(monkeypatch):
        r = api.get("/integrations/mcp")
        assert r.status_code == 200
        assert r.json()["result"]["serverInfo"]["name"] == "careeros"
