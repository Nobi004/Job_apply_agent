"""Verify the free deployment cannot start paid work or change demo data."""

import os
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.api import free_demo
from src.models.base import Base


@pytest.fixture()
def client(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    monkeypatch.setenv("FREE_DEMO", "true")
    monkeypatch.setenv("DATABASE_URL", "sqlite:////home/careeros-demo/demo.db")
    monkeypatch.setattr(free_demo, "init_models", lambda: None)
    monkeypatch.setattr(free_demo, "create_session", sessionmaker(bind=engine))
    from src.api.deps import get_db

    def database():
        with sessionmaker(bind=engine)() as session:
            yield session
            session.commit()

    free_demo.app.dependency_overrides[get_db] = database
    try:
        with patch.object(os, "makedirs"), TestClient(free_demo.app) as api:
            yield api
    finally:
        free_demo.app.dependency_overrides.clear()
        engine.dispose()


def test_demo_login_and_fictional_jobs(client):
    response = client.post("/auth/login", json={"email": "demo@example.com", "password": "CareerOS-Demo-2026!"})
    assert response.status_code == 200
    token = response.json()["access_token"]
    response = client.get("/jobs", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert "fictional" in response.text


@pytest.mark.parametrize("path", ["/search/now", "/applications/1/generate-resume", "/resumes", "/profile", "/auth/register", "/telegram/send-digest"])
def test_mutations_are_disabled(client, path):
    response = client.post('/auth/login', json={'email': 'demo@example.com', 'password': 'CareerOS-Demo-2026!'})
    client.headers['Authorization'] = 'Bearer ' + response.json()['access_token']
    assert client.post(path, json={}).status_code == 403


def test_no_paid_or_admin_get_triggers(client):
    for path in ("/auth/google", "/admin/users", "/intelligence/market"):
        assert client.get(path).status_code == 403


def test_google_login_redirects_without_paid_services(client, monkeypatch):
    from urllib.parse import parse_qs, urlparse

    callback = "https://careeros-demo-ui-nobi.azurewebsites.net/api/auth/google/callback"
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client")
    monkeypatch.setenv("GOOGLE_REDIRECT_URI", callback)
    response = client.get("/auth/google/login", follow_redirects=False)
    assert response.status_code == 302
    location = urlparse(response.headers["location"])
    assert location.netloc == "accounts.google.com"
    params = parse_qs(location.query)
    assert params["redirect_uri"] == [callback]
    assert params["code_challenge_method"] == ["S256"]
    assert "careeros_oauth_state=" in response.headers["set-cookie"]
    assert "HttpOnly" in response.headers["set-cookie"]
    assert client.get("/auth/google/callback?state=invalid&code=invalid").status_code == 400


def test_demo_entrypoint_refuses_non_demo_database(monkeypatch):
    monkeypatch.setenv("FREE_DEMO", "true")
    monkeypatch.setenv("DATABASE_URL", "postgresql://production")
    with pytest.raises(RuntimeError, match="isolated"):
        with TestClient(free_demo.app):
            pass
