"""Auth token tests — session tables migration first (TDD)."""
import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")
os.environ.setdefault("TESTING", "true")

from datetime import datetime, timezone

import pytest
import sqlalchemy as sa
from alembic.config import Config
from alembic.script import ScriptDirectory


def _script():
    return ScriptDirectory.from_config(Config("alembic.ini"))


def test_auth_migration_single_head_after_e7f8a9b0c1d2():
    script = _script()
    heads = script.get_heads()
    assert len(heads) == 1
    # Walk the full ancestry (the one sanctioned admin/resume merge head has
    # two parents; every other revision must have at most one).
    seen: set[str] = set()
    merges = 0
    stack = list(heads)
    while stack:
        rev_id = stack.pop()
        if rev_id is None or rev_id in seen:
            continue
        seen.add(rev_id)
        rev = script.get_revision(rev_id)
        parents = rev.down_revision if isinstance(rev.down_revision, tuple) else (rev.down_revision,)
        live = [p for p in parents if p is not None]
        if len(live) > 1:
            merges += 1
        stack.extend(live)
    assert merges <= 1, f"more than one merge head ancestor: {seen}"
    assert "e7f8a9b0c1d2" in seen
    assert "59bda3d505e9" in seen
    assert "d1e2f3a4b5c6" in seen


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


def _clear_overrides():
    from src.api.main import app

    app.dependency_overrides.clear()


def test_cookie_auth_accepted(client):
    _clear_overrides()
    client.cookies.set("careeros_at", client.user_token)
    assert client.get("/auth/me").status_code == 200


def test_bearer_still_works(client):
    from tests.conftest import auth_header

    _clear_overrides()
    assert client.get("/auth/me", headers=auth_header(client.user_token)).status_code == 200


def test_require_verified_unit():
    from types import SimpleNamespace

    from fastapi import HTTPException

    from src.api.deps import require_verified

    with pytest.raises(HTTPException) as exc:
        require_verified(SimpleNamespace(email_verified_at=None))
    assert exc.value.status_code == 403
    user = SimpleNamespace(email_verified_at=datetime.now(timezone.utc))
    assert require_verified(user) is user


def test_changed_password_invalidates_old_tokens(client):
    import time

    from src.auth import create_access_token
    from src.db import create_session
    from src.models.user import User
    from tests.conftest import auth_header

    _clear_overrides()
    db = create_session()
    user = db.query(User).filter(User.id == client.user_id).first()
    user.password_changed_at = datetime.now(timezone.utc)
    db.commit()
    db.close()

    time.sleep(0.01)
    fresh = create_access_token({"sub": str(client.user_id)})
    assert client.get("/auth/me", headers=auth_header(fresh)).status_code == 200

    import time as _time

    stale = create_access_token({"sub": str(client.user_id), "iat": int(_time.time()) - 3600})
    assert client.get("/auth/me", headers=auth_header(stale)).status_code == 401


def test_origin_rejected_for_cookie_mutation():
    from fastapi import HTTPException
    from starlette.requests import Request

    from src.api.deps import _assert_same_origin

    def req_with_origin(origin):
        headers = [(b"origin", origin.encode())] if origin else []
        return Request(
            {
                "type": "http",
                "method": "POST",
                "headers": headers,
                "query_string": b"",
                "server": ("test", 80),
                "scheme": "http",
                "path": "/",
            }
        )

    with pytest.raises(HTTPException) as exc:
        _assert_same_origin(req_with_origin("https://evil.com"))
    assert exc.value.status_code == 403
    _assert_same_origin(req_with_origin(None))
    _assert_same_origin(req_with_origin("http://localhost:3000"))


def _login(client, email="test@example.com", password="testpass123", remember=False):
    return client.post(
        "/auth/login", json={"email": email, "password": password, "remember": remember}
    )


def _real_auth(client):
    """Use real auth dependencies (not conftest overrides) for session tests."""
    from src.api.main import app

    app.dependency_overrides.clear()


def _cookie(rt=None, at=None):
    parts = []
    if rt:
        parts.append(f"careeros_rt={rt}")
    if at:
        parts.append(f"careeros_at={at}")
    return {"Cookie": "; ".join(parts)}


def test_refresh_rotates_and_old_dies(client):
    _real_auth(client)
    assert _login(client).status_code == 200
    old_rt = client.cookies["careeros_rt"]
    r = client.post("/auth/refresh", headers=_cookie(rt=old_rt))
    assert r.status_code == 200
    assert r.json()["refresh_token"] != old_rt
    r2 = client.post("/auth/refresh", json={"refresh_token": old_rt})
    assert r2.status_code == 401


def test_logout_clears_and_revokes(client):
    _real_auth(client)
    assert _login(client).status_code == 200
    old_rt = client.cookies["careeros_rt"]
    old_at = client.cookies["careeros_at"]
    r = client.post("/auth/logout", headers=_cookie(rt=old_rt, at=old_at))
    assert r.status_code == 200
    assert "careeros_rt" not in client.cookies
    r2 = client.post("/auth/refresh", json={"refresh_token": old_rt})
    assert r2.status_code == 401


def test_logout_everywhere_kills_family(client):
    _real_auth(client)
    assert _login(client).status_code == 200
    rt1 = client.cookies["careeros_rt"]
    at1 = client.cookies["careeros_at"]
    assert _login(client).status_code == 200
    rt2 = client.cookies["careeros_rt"]
    assert rt1 != rt2
    assert client.post("/auth/logout-everywhere", headers=_cookie(at=at1)).status_code == 200
    assert client.post("/auth/refresh", json={"refresh_token": rt1}).status_code == 401
    assert client.post("/auth/refresh", json={"refresh_token": rt2}).status_code == 401


def test_remember_me_extends_refresh(client):
    r = _login(client, remember=True)
    assert r.status_code == 200
    set_cookies = r.headers.get_list("set-cookie")
    rt_headers = [h for h in set_cookies if h.startswith("careeros_rt=")]
    assert rt_headers and "2592000" in rt_headers[0]
