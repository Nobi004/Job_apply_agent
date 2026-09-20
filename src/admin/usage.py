"""Usage ledger service — reserve/consume/release exactly once."""

from __future__ import annotations

from sqlalchemy.exc import IntegrityError

from ..models.admin_ops import UsageLedgerEntry, UsageOperation


class QuotaExceeded(Exception):
    """Allowance exhausted for this account/meter."""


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


def reserve(db, *, user_id: int, meter: str, operation_key: str, units: int = 1, allowance: int | None = None):
    """Atomically reserve quota. Second caller with same key gets existing (no double debit).

    When allowance is given, the live-units check runs inside the same
    transaction window as the insert; the unique operation key guarantees at
    most one winner per key, and SQLite serializes writers (PostgreSQL
    deployments should run this at REPEATABLE READ or higher).
    """
    # Idempotent replay first: the same logical operation never double-debits,
    # even when the allowance is now exhausted.
    existing = db.query(UsageOperation).filter(UsageOperation.operation_key == operation_key).first()
    if existing:
        return existing, False
    if allowance is not None and _live_units(db, user_id=user_id, meter=meter) + units > allowance:
        raise QuotaExceeded(f"allowance {allowance} exhausted for {meter}")
    op = UsageOperation(user_id=user_id, meter=meter, operation_key=operation_key, status="reserved", units=units)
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
            delta=-units,
            entry_type="reserve",
            reason="reserve",
            actor="system",
        )
    )
    db.commit()
    return op, True


def consume(db, operation_key: str):
    op = db.query(UsageOperation).filter(UsageOperation.operation_key == operation_key).first()
    if not op or op.status != "reserved":
        return None
    op.status = "consumed"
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
    op = db.query(UsageOperation).filter(UsageOperation.operation_key == operation_key).first()
    if not op or op.status != "reserved":
        return None
    op.status = "released"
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
