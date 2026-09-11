"""Auth token tests — session tables migration first (TDD)."""
import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")
os.environ.setdefault("TESTING", "true")

import pytest
import sqlalchemy as sa
from alembic.config import Config
from alembic.script import ScriptDirectory


def _script():
    return ScriptDirectory.from_config(Config("alembic.ini"))


def test_auth_migration_single_head_after_e7f8a9b0c1d2():
    heads = _script().get_heads()
    assert len(heads) == 1
    rev = _script().get_revision(heads[0])
    assert rev.down_revision == "e7f8a9b0c1d2"


def test_auth_tables_created_on_fresh_sqlite(tmp_path):
    from alembic import command

    url = f"sqlite:///{tmp_path}/auth_test.db"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")

    eng = sa.create_engine(url)
    try:
        names = set(sa.inspect(eng).get_table_names())
        assert {"refresh_tokens", "email_otps"} <= names
        user_cols = {c["name"] for c in sa.inspect(eng).get_columns("users")}
        assert {
            "email_verified_at",
            "failed_login_count",
            "locked_until",
            "password_changed_at",
            "google_sub",
        } <= user_cols
    finally:
        eng.dispose()


@pytest.fixture
def db_session(tmp_path):
    """Isolated sqlite DB built from models (mirrors migrated schema)."""
    import sqlalchemy.orm as orm

    from src.models.auth_session import EmailOTP, RefreshToken
    from src.models.base import Base
    from src.models.user import AuditLog, User

    assert RefreshToken.__tablename__ == "refresh_tokens"
    assert EmailOTP.__tablename__ == "email_otps"
    assert AuditLog.__tablename__ == "audit_logs"

    eng = sa.create_engine(f"sqlite:///{tmp_path}/tokens.db")
    Base.metadata.create_all(eng)
    session = orm.sessionmaker(bind=eng)()
    session.add(
        User(
            email="tok@example.com",
            username="tokuser",
            hashed_password="x",
        )
    )
    session.commit()
    try:
        yield session
    finally:
        session.close()
        eng.dispose()


def test_rotation_invalidates_old_token(db_session):
    from src.auth.tokens import ReuseDetected, create_token_pair, rotate_refresh_token

    pair = create_token_pair(db_session, user_id=1, ip="1.1.1.1", user_agent="t")
    assert pair.access_token and pair.refresh_token
    pair2 = rotate_refresh_token(db_session, pair.refresh_token, "1.1.1.1", "t")
    assert pair2.refresh_token != pair.refresh_token
    with pytest.raises(ReuseDetected):
        rotate_refresh_token(db_session, pair.refresh_token, "1.1.1.1", "t")


def test_reuse_revokes_family_and_audit(db_session):
    from src.auth.tokens import ReuseDetected, create_token_pair, rotate_refresh_token
    from src.models.auth_session import RefreshToken
    from src.models.user import AuditLog

    pair = create_token_pair(db_session, user_id=1, ip="1.1.1.1", user_agent="t")
    rotate_refresh_token(db_session, pair.refresh_token, "1.1.1.1", "t")
    with pytest.raises(ReuseDetected):
        rotate_refresh_token(db_session, pair.refresh_token, "9.9.9.9", "evil")
    active = (
        db_session.query(RefreshToken)
        .filter(RefreshToken.user_id == 1, RefreshToken.revoked_at.is_(None))
        .count()
    )
    assert active == 0
    assert (
        db_session.query(AuditLog)
        .filter(AuditLog.action == "auth.refresh_reuse")
        .count()
        == 1
    )
