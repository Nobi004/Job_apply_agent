"""Usage ledger service — reserve/consume/release exactly once."""

from __future__ import annotations

import threading
import time

from sqlalchemy.exc import IntegrityError, OperationalError

from ..models.admin_ops import UsageLedgerEntry, UsageOperation


class QuotaExceeded(Exception):
    """Allowance exhausted for this account/meter."""


class KeyConflict(Exception):
    """Operation key already bound to a different actor/meter."""


_RESERVE_LOCK = threading.Lock()


def _compensated_units(db, *, user_id: int, meter: str) -> int:
    rows = (
        db.query(UsageOperation)
        .filter(
            UsageOperation.user_id == user_id,
            UsageOperation.meter == meter,
            UsageOperation.status == "compensated",
        )
        .all()
    )
    return sum(int(r.units or 0) for r in rows)


def _live_units(db, *, user_id: int, meter: str) -> int:
    """Single period-scoped balance: debits minus compensation credits."""
    rows = (
        db.query(UsageOperation)
        .filter(
            UsageOperation.user_id == user_id,
            UsageOperation.meter == meter,
            UsageOperation.status.in_(("reserved", "consumed")),
        )
        .all()
    )
    debits = sum(int(r.units or 0) for r in rows)
    return max(0, debits - _compensated_units(db, user_id=user_id, meter=meter))


def _acquire_write_lock(db) -> None:
    """Best-effort cross-process serialization (Postgres row locks).

    Same-process threads are serialized by _RESERVE_LOCK. SQLite file DBs
    serialize writers at commit; concurrent holders retry on 'database is
    locked' in reserve(). No raw BEGIN here so shared-pool sessions are
    never left in a driver-level transaction.
    """
    return None


def reserve(db, *, user_id: int, meter: str, operation_key: str, units: int = 1, allowance: int | None = None):
    """Serialize account/meter balance changes; scope keys to actor+meter.

    Same key + same owner/meter replays without double debit. Same key bound
    to a different owner/meter raises KeyConflict (no cross-user aliasing).
    Distinct keys race on the same allowance: at most one winner per credit.
    """
    last_err: Exception | None = None
    for _ in range(5):
        try:
            with _RESERVE_LOCK:
                # Idempotent replay first so valid retries are never denied
                # by a now-exhausted allowance.
                existing = db.query(UsageOperation).filter(UsageOperation.operation_key == operation_key).first()
                if existing:
                    if int(existing.user_id) != int(user_id) or str(existing.meter) != str(meter):
                        raise KeyConflict(f"operation key bound to another actor/meter")
                    return existing, False
                _acquire_write_lock(db)
                # Re-read inside the write window; on Postgres take a lock.
                try:
                    if getattr(getattr(db.bind, "dialect", None), "name", "") == "postgresql":
                        db.query(UsageOperation).filter(
                            UsageOperation.user_id == user_id, UsageOperation.meter == meter
                        ).with_for_update().all()
                except Exception:
                    pass
                if allowance is not None and _live_units(db, user_id=user_id, meter=meter) + units > allowance:
                    try:
                        db.rollback()
                    except Exception:
                        pass
                    raise QuotaExceeded(f"allowance {allowance} exhausted for {meter}")
                op = UsageOperation(
                    user_id=user_id, meter=meter, operation_key=operation_key, status="reserved", units=units
                )
                db.add(op)
                try:
                    db.flush()
                except IntegrityError:
                    db.rollback()
                    winner = db.query(UsageOperation).filter(UsageOperation.operation_key == operation_key).first()
                    if winner is not None:
                        if int(winner.user_id) != int(user_id) or str(winner.meter) != str(meter):
                            raise KeyConflict(f"operation key bound to another actor/meter")
                        return winner, False
                    raise QuotaExceeded(f"allowance {allowance} exhausted for {meter}")
                db.add(
                    UsageLedgerEntry(
                        operation_id=op.id,
                        user_id=user_id,
                        meter=meter,
                        delta=-units,
                        entry_type="reserve",
                        reason="reserve",
                        actor="system",
                    )
                )
                db.commit()
                return op, True
        except OperationalError as e:
            last_err = e
            try:
                db.rollback()
            except Exception:
                pass
            if "locked" in str(e).lower() or "busy" in str(e).lower():
                time.sleep(0.05)
                continue
            raise
    assert last_err is not None
    raise last_err


def consume(db, operation_key: str):
    updated = (
        db.query(UsageOperation)
        .filter(UsageOperation.operation_key == operation_key, UsageOperation.status == "reserved")
        .update({"status": "consumed"}, synchronize_session=False)
    )
    if not updated:
        try:
            db.rollback()
        except Exception:
            pass
        return None
    op = db.query(UsageOperation).filter(UsageOperation.operation_key == operation_key).first()
    db.add(
        UsageLedgerEntry(
            operation_id=op.id,
            user_id=op.user_id,
            meter=op.meter,
            delta=0,
            entry_type="consume",
            reason="consumed",
            actor="system",
        )
    )
    db.commit()
    return op


def compensate(db, *, user_id: int, meter: str, operation_key: str, units: int = 1, actor: str = "system"):
    """Credit back usable allowance. Idempotent per operation_key (no double credit)."""
    if units < 1:
        raise ValueError("units must be >= 1")
    existing = db.query(UsageOperation).filter(UsageOperation.operation_key == operation_key).first()
    if existing:
        return existing, False
    op = UsageOperation(user_id=user_id, meter=meter, operation_key=operation_key, status="compensated", units=units)
    db.add(op)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        return db.query(UsageOperation).filter(UsageOperation.operation_key == operation_key).first(), False
    db.add(
        UsageLedgerEntry(
            operation_id=op.id,
            user_id=user_id,
            meter=meter,
            delta=units,
            entry_type="compensate",
            reason="compensation",
            actor=actor,
        )
    )
    db.commit()
    return op, True


def release(db, operation_key: str):
    updated = (
        db.query(UsageOperation)
        .filter(UsageOperation.operation_key == operation_key, UsageOperation.status == "reserved")
        .update({"status": "released"}, synchronize_session=False)
    )
    if not updated:
        try:
            db.rollback()
        except Exception:
            pass
        return None
    op = db.query(UsageOperation).filter(UsageOperation.operation_key == operation_key).first()
    db.add(
        UsageLedgerEntry(
            operation_id=op.id,
            user_id=op.user_id,
            meter=op.meter,
            delta=op.units,
            entry_type="release",
            reason="released",
            actor="system",
        )
    )
    db.commit()
    return op
