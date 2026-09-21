"""Auth OTP tests — issue/verify service first (TDD)."""

import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")
os.environ.setdefault("TESTING", "true")

from datetime import datetime, timezone

import pytest
import sqlalchemy as sa
import sqlalchemy.orm as orm


@pytest.fixture
def otp_db(tmp_path):
    from src.models.auth_session import EmailOTP
    from src.models.base import Base
    from src.models.user import User

    assert EmailOTP.__tablename__ == "email_otps"
    eng = sa.create_engine(f"sqlite:///{tmp_path}/otp.db")
    Base.metadata.create_all(eng)
    session = orm.sessionmaker(bind=eng)()
    session.add(User(email="otp@example.com", username="otpuser", hashed_password="x"))
    session.commit()
    try:
        yield session
    finally:
        session.close()
        eng.dispose()


def test_wrong_code_fails_and_counts_attempts(otp_db):
    from src.auth.otp import issue_otp, verify_otp

    code = issue_otp(otp_db, 1, "verify")
    assert len(code) == 6 and code.isdigit()
    assert verify_otp(otp_db, 1, "verify", "000000") is False
    assert verify_otp(otp_db, 1, "verify", code) is True
    assert verify_otp(otp_db, 1, "verify", code) is False  # consumed


def test_resend_cooldown_blocks_immediate_reissue(otp_db):
    from src.auth.otp import CooldownActive, issue_otp

    issue_otp(otp_db, 1, "verify")
    with pytest.raises(CooldownActive):
        issue_otp(otp_db, 1, "verify")


def test_expired_code_rejected(otp_db):
    from datetime import timedelta

    from src.auth.otp import issue_otp, verify_otp
    from src.models.auth_session import EmailOTP

    code = issue_otp(otp_db, 1, "reset")
    row = otp_db.query(EmailOTP).filter_by(user_id=1, purpose="reset").first()
    row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    otp_db.commit()
    assert verify_otp(otp_db, 1, "reset", code) is False


def test_reissue_invalidates_prior_live_code(otp_db):
    from datetime import timedelta

    from src.auth.otp import issue_otp, verify_otp
    from src.models.auth_session import EmailOTP

    old_code = issue_otp(otp_db, 1, "verify")
    # Age the first code past the resend cooldown (still within TTL).
    row = otp_db.query(EmailOTP).filter_by(user_id=1, purpose="verify").first()
    row.created_at = datetime.now(timezone.utc) - timedelta(seconds=61)
    otp_db.commit()
    new_code = issue_otp(otp_db, 1, "verify")
    assert verify_otp(otp_db, 1, "verify", new_code) is True
    assert verify_otp(otp_db, 1, "verify", old_code) is False


def test_attempt_cap_locks_code(otp_db):
    from src.auth.otp import TooManyAttempts, issue_otp, verify_otp

    code = issue_otp(otp_db, 1, "verify")
    for _ in range(5):
        assert verify_otp(otp_db, 1, "verify", "000000") is False
    with pytest.raises(TooManyAttempts):
        verify_otp(otp_db, 1, "verify", code)


def test_register_verify_then_login(client):
    from src.api.main import app
    from src.auth.otp import issue_otp
    from src.db import create_session
    from src.models.user import User
    from tests.conftest import auth_header

    app.dependency_overrides.clear()
    r = client.post(
        "/auth/register",
        json={"email": "v@example.com", "username": "vuser", "password": "Test1234!xyz"},
    )
    assert r.status_code == 201
    token = r.json()["access_token"]
    assert client.get("/auth/me", headers=auth_header(token)).status_code == 200
    assert client.get("/jobs", headers=auth_header(token)).status_code == 403
    assert client.post("/auth/login", json={"email": "v@example.com", "password": "Test1234!xyz"}).status_code == 403

    db = create_session()
    user = db.query(User).filter_by(email="v@example.com").first()
    # Register already issued an OTP; clear it so the test controls the code.
    from src.models.auth_session import EmailOTP

    db.query(EmailOTP).filter_by(user_id=user.id, purpose="verify").delete()
    db.commit()
    code = issue_otp(db, user.id, "verify")
    db.close()
    assert client.post("/auth/verify", json={"code": code}, headers=auth_header(token)).status_code == 200

    lr = client.post("/auth/login", json={"email": "v@example.com", "password": "Test1234!xyz"})
    assert lr.status_code == 200
    assert client.get("/jobs", headers=auth_header(lr.json()["access_token"])).status_code == 200


def test_reset_flow(client):
    from src.auth.otp import issue_otp
    from src.db import create_session
    from src.models.user import User
    from src.api.main import app
    from tests.conftest import auth_header

    app.dependency_overrides.clear()
    r = client.post(
        "/auth/register",
        json={"email": "r@example.com", "username": "ruser", "password": "Test1234!xyz"},
    )
    assert r.status_code == 201
    token = r.json()["access_token"]

    db = create_session()
    user = db.query(User).filter_by(email="r@example.com").first()
    user.email_verified_at = datetime.now(timezone.utc)
    db.commit()
    code = issue_otp(db, user.id, "reset")
    db.close()

    bad = client.post(
        "/auth/reset",
        json={"email": "r@example.com", "code": "000000", "new_password": "Newpass123!xyz"},
    )
    assert bad.status_code == 400
    ok = client.post(
        "/auth/reset",
        json={"email": "r@example.com", "code": code, "new_password": "Newpass123!xyz"},
    )
    assert ok.status_code == 200
    assert (
        client.post("/auth/login", json={"email": "r@example.com", "password": "Test1234!xyz"}).status_code
        == 401
    )
    assert (
        client.post("/auth/login", json={"email": "r@example.com", "password": "Newpass123!xyz"}).status_code
        == 200
    )
    assert client.post(
        "/auth/reset",
        json={"email": "r@example.com", "code": code, "new_password": "Other123!xyz"},
        headers=auth_header(token),
    ).status_code in (400, 401)
