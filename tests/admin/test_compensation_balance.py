"""A2 RED: compensation must restore usable allowance (guard + inspector agree)."""
import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")

from datetime import datetime, timezone

from src.auth import hash_password
from src.db import create_session, get_engine
from src.entitlements import evaluate
from src.models.admin_ops import UsageOperation
from src.models.base import Base
from src.models.user import User


def _setup():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = create_session()
    u = User(
        email="comp@example.com",
        username="compuser",
        hashed_password=hash_password("test123"),
        is_active=True,
        email_verified_at=datetime.now(timezone.utc),
    )
    db.add(u)
    db.commit()
    uid = u.id
    db.close()
    return uid


def test_compensation_restores_allowance_once():
    from src.admin import usage

    uid = _setup()
    db = create_session()
    try:
        # consume 1 unit via reserve+consume
        op, created = usage.reserve(db, user_id=uid, meter="resume.generated", operation_key="op-consume-1", units=1, allowance=9999)
        assert created
        usage.consume(db, "op-consume-1")
        before = evaluate(db, uid, "resume.generated")
        assert before["consumed"] == 1, before
        remaining_before = before["remaining"]

        usage.compensate(db, user_id=uid, meter="resume.generated", operation_key="comp-1", units=1, actor="staff:1")

        after = evaluate(db, uid, "resume.generated")
        assert after["remaining"] == remaining_before + 1, f"expected +1, got {before} -> {after}"
        assert after["consumed"] == 0, after
        # inspector (live units) agrees
        assert usage._live_units(db, user_id=uid, meter="resume.generated") == 0
    finally:
        db.close()


def test_compensation_idempotent_per_key():
    from src.admin import usage

    uid = _setup()
    db = create_session()
    try:
        op, _ = usage.reserve(db, user_id=uid, meter="resume.generated", operation_key="op-c2", units=1, allowance=9999)
        usage.consume(db, "op-c2")
        usage.compensate(db, user_id=uid, meter="resume.generated", operation_key="comp-dup", units=1, actor="staff:1")
        mid = evaluate(db, uid, "resume.generated")["remaining"]
        usage.compensate(db, user_id=uid, meter="resume.generated", operation_key="comp-dup", units=1, actor="staff:1")
        again = evaluate(db, uid, "resume.generated")["remaining"]
        assert again == mid, f"duplicate key double-credited: {mid} -> {again}"
    finally:
        db.close()
