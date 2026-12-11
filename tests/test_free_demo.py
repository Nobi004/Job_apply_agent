"""Verify the free deployment cannot start paid work or change demo data."""

import os
import secrets
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.api import free_demo
from src.models.base import Base

DEMO_PASSWORD = secrets.token_urlsafe(24)


@pytest.fixture()
def client(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    monkeypatch.setenv("FREE_DEMO", "true")
    monkeypatch.setenv("FREE_DEMO_PASSWORD", DEMO_PASSWORD)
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
    response = client.post("/auth/login", json={"email": "demo@example.com", "password": DEMO_PASSWORD})
    assert response.status_code == 200
    token = response.json()["access_token"]
    response = client.get("/jobs", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert "fictional" in response.text


@pytest.mark.parametrize("path", ["/search/now", "/applications/1/generate-resume", "/resumes", "/profile", "/auth/register", "/telegram/send-digest"])
def test_mutations_are_disabled(client, path):
    response = client.post('/auth/login', json={'email': 'demo@example.com', 'password': DEMO_PASSWORD})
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
    monkeypatch.setenv("FREE_DEMO_PASSWORD", DEMO_PASSWORD)
    monkeypatch.setenv("DATABASE_URL", "postgresql://production")
    with pytest.raises(RuntimeError, match="isolated"):
        with TestClient(free_demo.app):
            pass


def test_free_staff_auth_is_separate_and_revocable(client, monkeypatch):
    from src.api.free_admin import login_limiter
    from src.auth import hash_password
    from src.models.admin import AdminPrincipal

    monkeypatch.setenv('JWT_SECRET_KEY', 'test-admin-secret-with-at-least-32-characters')
    login_limiter._memory_store.clear()
    with free_demo.create_session() as db:
        db.add(AdminPrincipal(email='owner@example.com', roles='owner',
                              hashed_password=hash_password('FictionalStaffPassword!123')))
        db.commit()
    assert client.get('/admin/v1/users').status_code == 401
    demo = client.post('/auth/login', json={'email': 'demo@example.com', 'password': DEMO_PASSWORD})
    assert client.get('/admin/v1/users', headers={'Authorization': 'Bearer ' + demo.json()['access_token']}).status_code == 401
    assert client.post('/admin/v1/auth/login', json={'email': 'owner@example.com', 'password': 'incorrect'}).status_code == 401
    staff = client.post('/admin/v1/auth/login', json={'email': 'owner@example.com', 'password': 'FictionalStaffPassword!123'})
    assert staff.status_code == 200, staff.text
    headers = {'Authorization': 'Bearer ' + staff.json()['access_token']}
    for path in ('/users', '/cases', '/audit-events', '/dashboards/founder', '/dashboards/operations'):
        result = client.get('/admin/v1' + path, headers=headers)
        assert result.status_code == 200, result.text
    assert client.get('/jobs', headers=headers).status_code == 401
    assert client.post('/admin/v1/users/1/reveal', headers=headers, json={'fields': ['email']}).status_code == 428
    assert client.post('/admin/v1/auth/logout', headers=headers).status_code == 200
    assert client.get('/admin/v1/users', headers=headers).status_code == 401
    login_limiter._memory_store.clear()


def test_free_staff_login_does_not_enroll_and_is_rate_limited(client):
    from src.api.free_admin import login_limiter
    from src.models.admin import AdminPrincipal

    login_limiter._memory_store.clear()
    for _ in range(5):
        assert client.post('/admin/v1/auth/login', json={'email': 'unknown@example.com', 'password': 'invalid'}).status_code == 401
    response = client.post('/admin/v1/auth/login', json={'email': 'unknown@example.com', 'password': 'invalid'})
    assert response.status_code == 429 and response.headers['retry-after']
    with free_demo.create_session() as db:
        assert db.query(AdminPrincipal).count() == 0
    login_limiter._memory_store.clear()


@pytest.mark.parametrize('path', ['/exports', '/report-schedules', '/data-requests', '/platform/pauses'])
def test_free_admin_excludes_integrations_and_background_work(client, path):
    assert client.post('/admin/v1' + path, json={}).status_code == 403


def test_startup_adds_missing_pkce_columns_to_old_oauth_grants(monkeypatch):
    """A pre-PKCE demo database must be upgraded in place at startup.

    The live /home/careeros-demo SQLite file persists across deploys and
    create_all never alters existing tables; without this recovery every
    token-exchange query 500s on the missing code_challenge columns.
    """
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    with engine.begin() as conn:
        # Old (pre-PKCE) oauth_grants shape as created by the previous build.
        conn.exec_driver_sql(
            "CREATE TABLE oauth_grants ("
            "id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, client_id INTEGER NOT NULL, "
            "token_hash TEXT NOT NULL, scopes TEXT NOT NULL, "
            "expires_at DATETIME NOT NULL, revoked_at DATETIME, created_at DATETIME)"
        )
        conn.exec_driver_sql(
            "INSERT INTO oauth_grants (user_id, client_id, token_hash, scopes, expires_at) "
            "VALUES (1, 1, 'hash', 'ats:scan', '2030-01-01 00:00:00')"
        )
    monkeypatch.setattr(free_demo, "create_session", sessionmaker(bind=engine))
    try:
        free_demo._add_missing_oauth_grant_columns()
        with engine.connect() as conn:
            cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(oauth_grants)").fetchall()}
            assert {"code_challenge", "code_challenge_method"} <= cols
            # Existing rows survive the in-place upgrade.
            assert conn.exec_driver_sql("SELECT COUNT(*) FROM oauth_grants").scalar() == 1
        # Idempotent: a second startup pass is a no-op.
        free_demo._add_missing_oauth_grant_columns()
    finally:
        engine.dispose()


def test_startup_recovery_is_noop_on_current_schema(client):
    """Current-shape databases (fresh create_all) are left untouched."""
    free_demo._add_missing_oauth_grant_columns()  # client fixture already booted lifespan
