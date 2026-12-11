"""Judge demo login: POST /auth/demo-login.

Off by default (404). With DEMO_LOGIN_ENABLED=true it signs in one shared
judge account, creates it with sample data on first use, and the account
cannot be opened with a password.
"""

import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")
os.environ.setdefault("TESTING", "true")
os.environ.setdefault("ENVIRONMENT", "test")

from src.db import create_session  # noqa: E402
from src.models.candidate import CandidateProfile  # noqa: E402
from src.models.job import Job  # noqa: E402
from src.models.user import User  # noqa: E402
from src.api.routes.auth import DEMO_JUDGE_EMAIL  # noqa: E402


def test_demo_login_disabled_by_default(unauth_client, monkeypatch):
    monkeypatch.delenv("DEMO_LOGIN_ENABLED", raising=False)
    r = unauth_client.post("/auth/demo-login")
    assert r.status_code == 404


def test_demo_login_opens_judge_account_with_sample_data(unauth_client, monkeypatch):
    monkeypatch.setenv("DEMO_LOGIN_ENABLED", "true")
    r = unauth_client.post("/auth/demo-login")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["access_token"] and body["refresh_token"]
    assert body["user"]["email"] == DEMO_JUDGE_EMAIL
    assert body["candidate_id"] is not None

    # Usable immediately with the access token.
    me = unauth_client.get("/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == DEMO_JUDGE_EMAIL


def test_demo_login_reuses_one_account_and_sample_jobs(unauth_client, monkeypatch):
    monkeypatch.setenv("DEMO_LOGIN_ENABLED", "true")
    assert unauth_client.post("/auth/demo-login").status_code == 200
    assert unauth_client.post("/auth/demo-login").status_code == 200

    db = create_session()
    try:
        users = db.query(User).filter(User.email == DEMO_JUDGE_EMAIL).all()
        assert len(users) == 1
        assert db.query(CandidateProfile).filter_by(user_id=users[0].id).count() == 1
        assert db.query(Job).filter_by(user_id=users[0].id).count() == 3
    finally:
        db.close()


def test_demo_jobs_have_fit_breakdown(unauth_client, monkeypatch):
    monkeypatch.setenv("DEMO_LOGIN_ENABLED", "true")
    assert unauth_client.post("/auth/demo-login").status_code == 200
    db = create_session()
    try:
        user = db.query(User).filter(User.email == DEMO_JUDGE_EMAIL).first()
        jobs = db.query(Job).filter_by(user_id=user.id).all()
        assert len(jobs) == 3
        for job in jobs:
            assert job.role_fit and job.skill_fit and job.career_growth
    finally:
        db.close()


def test_judge_account_has_search_keywords(unauth_client, monkeypatch):
    from src.models.search_preferences import SearchPreferences

    monkeypatch.setenv("DEMO_LOGIN_ENABLED", "true")
    assert unauth_client.post("/auth/demo-login").status_code == 200
    db = create_session()
    try:
        user = db.query(User).filter(User.email == DEMO_JUDGE_EMAIL).first()
        prefs = db.query(SearchPreferences).filter_by(user_id=user.id).first()
        assert prefs is not None and "python" in prefs.keywords
    finally:
        db.close()


def test_existing_demo_jobs_without_breakdown_are_backfilled(unauth_client, monkeypatch):
    monkeypatch.setenv("DEMO_LOGIN_ENABLED", "true")
    assert unauth_client.post("/auth/demo-login").status_code == 200
    db = create_session()
    try:
        user = db.query(User).filter(User.email == DEMO_JUDGE_EMAIL).first()
        job = db.query(Job).filter_by(user_id=user.id, title="Data Analyst").first()
        job.role_fit = 0
        job.skill_fit = 0
        db.commit()
    finally:
        db.close()
    assert unauth_client.post("/auth/demo-login").status_code == 200
    db = create_session()
    try:
        job = db.query(Job).filter_by(title="Data Analyst").first()
        assert job.role_fit == 74 and job.skill_fit == 72
    finally:
        db.close()


def test_judge_account_cannot_log_in_with_password(unauth_client, monkeypatch):
    monkeypatch.setenv("DEMO_LOGIN_ENABLED", "true")
    assert unauth_client.post("/auth/demo-login").status_code == 200
    r = unauth_client.post(
        "/auth/login",
        json={"email": DEMO_JUDGE_EMAIL, "password": "Guessed-Password-2026!"},
    )
    assert r.status_code == 401
