"""Usage ledger service — reserve/consume/release exactly once."""

from __future__ import annotations

from sqlalchemy.exc import IntegrityError

from ..models.admin_ops import UsageLedgerEntry, UsageOperation


def reserve(db, *, user_id: int, meter: str, operation_key: str, units: int = 1):
    """Atomically reserve quota. Second caller with same key gets existing (no double debit)."""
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
