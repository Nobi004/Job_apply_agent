"""Tests for Sprint 8A: Auth + API Security.

Tests authentication enforcement, RBAC, password validation, token handling.
"""
import os
from datetime import datetime, timezone

import pytest

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")

from tests.conftest import auth_header, client, unauth_client
from src.auth import hash_password, verify_password, create_access_token, decode_access_token
from src.models.user import User
from src.db import create_session


class TestPasswordHashing:
    def test_hash_and_verify(self):
        hashed = hash_password("mypassword")
        assert verify_password("mypassword", hashed) is True

    def test_wrong_password(self):
        hashed = hash_password("mypassword")
        assert verify_password("wrongpassword", hashed) is False

    def test_different_hashes(self):
        h1 = hash_password("same_password")
        h2 = hash_password("same_password")
        assert h1 != h2  # Salt is random

    def test_empty_password(self):
        hashed = hash_password("")
        assert verify_password("", hashed) is True


class TestJWT:
    def test_create_and_decode(self):
        token = create_access_token({"sub": "123", "email": "test@test.com"})
        payload = decode_access_token(token)
        assert payload is not None
        assert payload["sub"] == "123"
        assert payload["email"] == "test@test.com"

    def test_invalid_token(self):
        payload = decode_access_token("invalid.token.here")
        assert payload is None

    def test_tampered_token(self):
        token = create_access_token({"sub": "123"})
        tampered = token[:-5] + "XXXXX"
        payload = decode_access_token(tampered)
        assert payload is None


class TestAuthEndpoints:
    def test_register_success(self, unauth_client):
        r = unauth_client.post("/auth/register", json={
            "email": "new@test.com",
            "username": "newuser",
            "password": "password1234",
        })
        assert r.status_code == 201
        data = r.json()
        assert "access_token" in data
        assert data["user"]["email"] == "new@test.com"

    def test_register_short_password(self, unauth_client):
        r = unauth_client.post("/auth/register", json={
            "email": "new@test.com",
            "username": "newuser",
            "password": "short",
        })
        assert r.status_code == 422  # Validation error

    def test_register_short_username(self, unauth_client):
        r = unauth_client.post("/auth/register", json={
            "email": "new@test.com",
            "username": "ab",
            "password": "password1234",
        })
        assert r.status_code == 422

    def test_register_duplicate_email(self, unauth_client):
        unauth_client.post("/auth/register", json={
            "email": "dup@test.com",
            "username": "user1",
            "password": "password1234",
        })
        r = unauth_client.post("/auth/register", json={
            "email": "dup@test.com",
            "username": "user2",
            "password": "password1234",
        })
        assert r.status_code == 409

    def test_login_success(self, unauth_client):
        unauth_client.post("/auth/register", json={
            "email": "login@test.com",
            "username": "loginuser",
            "password": "password1234",
        })
        db = create_session()
        db.query(User).filter_by(email="login@test.com").update(
            {"email_verified_at": datetime.now(timezone.utc)}
        )
        db.commit()
        db.close()
        r = unauth_client.post("/auth/login", json={
            "email": "login@test.com",
            "password": "password1234",
        })
        assert r.status_code == 200
        assert "access_token" in r.json()

    def test_login_wrong_password(self, unauth_client):
        unauth_client.post("/auth/register", json={
            "email": "login2@test.com",
            "username": "loginuser2",
            "password": "password1234",
        })
        r = unauth_client.post("/auth/login", json={
            "email": "login2@test.com",
            "password": "wrongpassword",
        })
        assert r.status_code == 401

    def test_get_me_authenticated(self, client):
        r = client.get("/auth/me")
        assert r.status_code == 200
        assert r.json()["email"] == "test@example.com"

    def test_get_me_unauthenticated(self, unauth_client):
        r = unauth_client.get("/auth/me")
        assert r.status_code == 401


class TestRouteProtection:
    """Test that all protected routes require authentication."""

    def test_jobs_requires_auth(self, unauth_client):
        r = unauth_client.get("/jobs")
        assert r.status_code == 401

    def test_jobs_with_auth(self, client):
        r = client.get("/jobs")
        assert r.status_code == 200

    def test_applications_requires_auth(self, unauth_client):
        r = unauth_client.get("/applications")
        assert r.status_code == 401

    def test_career_requires_auth(self, unauth_client):
        r = unauth_client.get("/career/analytics")
        assert r.status_code == 401

    def test_networking_requires_auth(self, unauth_client):
        r = unauth_client.get("/networking/contacts")
        assert r.status_code == 401

    def test_policy_requires_auth(self, unauth_client):
        r = unauth_client.get("/policy")
        assert r.status_code == 401

    def test_ats_requires_auth(self, unauth_client):
        r = unauth_client.post("/ats/scan", json={"resume_text": "test"})
        assert r.status_code == 401

    def test_intelligence_requires_auth(self, unauth_client):
        r = unauth_client.post("/intelligence/market/analyze", json={"jobs": []})
        assert r.status_code == 401

    def test_outreach_requires_auth(self, unauth_client):
        r = unauth_client.post("/outreach/generate", json={"recipient": {"name": "Test"}})
        assert r.status_code == 401

    def test_orchestration_requires_auth(self, unauth_client):
        r = unauth_client.post("/orchestration/pipeline/create", json={"stages": ["s1"]})
        assert r.status_code == 401

    def test_health_no_auth(self, unauth_client):
        r = unauth_client.get("/health")
        assert r.status_code == 200

    def test_auth_register_no_auth(self, unauth_client):
        r = unauth_client.post("/auth/register", json={
            "email": "pub@test.com",
            "username": "pubuser",
            "password": "password1234",
        })
        assert r.status_code == 201

    def test_auth_login_no_auth(self, unauth_client):
        r = unauth_client.post("/auth/login", json={
            "email": "pub@test.com",
            "password": "password1234",
        })
        # 401 because no user exists, but endpoint is accessible
        assert r.status_code == 401


class TestTokenExpiry:
    def test_expired_token_rejected(self, unauth_client):
        from datetime import timedelta
        token = create_access_token({"sub": "1", "email": "x@x.com"}, expires_delta=timedelta(seconds=-1))
        r = unauth_client.get("/jobs", headers=auth_header(token))
        assert r.status_code == 401


class TestPasswordValidation:
    def test_12_char_password_accepted(self, unauth_client):
        r = unauth_client.post("/auth/register", json={
            "email": "p@test.com",
            "username": "puser",
            "password": "123456789012",
        })
        assert r.status_code == 201

    def test_11_char_password_rejected(self, unauth_client):
        r = unauth_client.post("/auth/register", json={
            "email": "p@test.com",
            "username": "puser",
            "password": "12345678901",
        })
        assert r.status_code == 422
