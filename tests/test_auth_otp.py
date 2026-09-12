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


def test_attempt_cap_locks_code(otp_db):
    from src.auth.otp import TooManyAttempts, issue_otp, verify_otp

    code = issue_otp(otp_db, 1, "verify")
    for _ in range(5):
        assert verify_otp(otp_db, 1, "verify", "000000") is False
    with pytest.raises(TooManyAttempts):
        verify_otp(otp_db, 1, "verify", code)
