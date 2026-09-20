"""A3 RED: last-credit concurrency, key scoping, retry + failure release."""
import os
import threading

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")

from datetime import datetime, timezone

from src.auth import hash_password
from src.db import create_session, get_engine
from src.models.base import Base
from src.models.user import User


def _setup_user():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = create_session()
    u = User(
        email="race@example.com",
        username="raceuser",
        hashed_password=hash_password("test123"),
        is_active=True,
        email_verified_at=datetime.now(timezone.utc),
    )
    db.add(u)
    db.commit()
    uid = u.id
    db.close()
    return uid


def test_concurrent_last_credit_one_winner():
    from src.admin import usage

    uid = _setup_user()
    barrier = threading.Barrier(2)
    results = {}

    def worker(key, idx):
        # Independent engine/connection per thread: same file, no shared
        # StaticPool connection (which corrupts under true thread concurrency).
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker

        from src.db import get_database_url

        eng = create_engine(
            get_database_url(), connect_args={"check_same_thread": False, "timeout": 30}
        )
        try:
            from sqlalchemy import event as _sa_event

            @_sa_event.listens_for(eng, "connect")
            def _fk(dbapi_conn, _rec):
                try:
                    cur = dbapi_conn.cursor()
                    cur.execute("PRAGMA foreign_keys=ON")
                    cur.execute("PRAGMA journal_mode=WAL")
                    cur.execute("PRAGMA busy_timeout=30000")
                    cur.close()
                except Exception:
                    pass
        except Exception:
            pass
        Sess = sessionmaker(bind=eng, autocommit=False, autoflush=False, expire_on_commit=False)
        db = Sess()
        try:
            barrier.wait(timeout=10)
            try:
                op, created = usage.reserve(
                    db, user_id=uid, meter="resume.generated",
                    operation_key=key, units=1, allowance=1,
                )
                results[idx] = ("reserved", created)
            except Exception as e:
                try:
                    db.rollback()
                except Exception:
                    pass
                results[idx] = ("denied", str(type(e).__name__))
        finally:
            try:
                db.close()
            except Exception:
                pass
            try:
                eng.dispose()
            except Exception:
                pass

    t1 = threading.Thread(target=worker, args=("race-key-1", 0))
    t2 = threading.Thread(target=worker, args=("race-key-2", 1))
    t1.start()
    t2.start()
    t1.join(timeout=15)
    t2.join(timeout=15)

    db = create_session()
    try:
        from src.models.admin_ops import UsageOperation

        rows = db.query(UsageOperation).filter(
            UsageOperation.user_id == uid,
            UsageOperation.meter == "resume.generated",
            UsageOperation.status.in_(("reserved", "consumed")),
        ).all()
        live = usage._live_units(db, user_id=uid, meter="resume.generated")
    finally:
        db.close()
    assert live <= 1, f"over-allocated: live={live} results={results} rows={len(rows)}"
    winners = [v for v in results.values() if v[0] == "reserved" and v[1] is True]
    assert len(winners) == 1, f"expected exactly one winner, got {results}"


def test_no_cross_user_key_aliasing():
    from fastapi import HTTPException

    from src.admin import usage
    from src.entitlements import guard

    uid = _setup_user()
    db = create_session()
    try:
        u2 = User(
            email="race2@example.com", username="race2",
            hashed_password=hash_password("test123"), is_active=True,
            email_verified_at=datetime.now(timezone.utc),
        )
        db.add(u2)
        db.commit()
        uid2 = u2.id
    finally:
        db.close()

    db1 = create_session()
    try:
        guard(db1, uid, "resume.generated", "shared-key-1")
    finally:
        db1.close()

    db2 = create_session()
    try:
        try:
            guard(db2, uid2, "resume.generated", "shared-key-1")
        except HTTPException as e:
            assert e.status_code == 409, f"expected 409, got {e.status_code}"
            return
        raise AssertionError("cross-user key reuse must be rejected with 409")
    finally:
        db2.close()


def test_failed_attempt_releases_reservation():
    """Evidence engine without profile must not leave a live reservation."""
    from src.admin import usage

    uid = _setup_user()
    db = create_session()
    try:
        from src.entitlements import guard, settle_failure

        op = guard(db, uid, "cover_letter.generated", "cover:fail-1")
        # simulate 400 path: release
        settle_failure(db, "cover:fail-1")
        assert usage._live_units(db, user_id=uid, meter="cover_letter.generated") == 0
    finally:
        db.close()
