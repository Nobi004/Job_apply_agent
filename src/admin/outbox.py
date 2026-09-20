"""Domain outbox: atomic event rows with stable ids, idempotent consumers.

Producers write through publish() and flush in the SAME transaction as the
domain change (callers commit). Consumers deduplicate on event_id.
"""

from __future__ import annotations

import json
from typing import Any


def publish(db, event_id: str, event_name: str, payload: dict[str, Any] | None = None, schema_version: int = 1) -> bool:
    """Insert an outbox row unless the id already exists. True if created."""
    from sqlalchemy.exc import IntegrityError

    from ..models.admin_tail import OutboxEvent

    row = OutboxEvent(
        event_id=event_id,
        event_name=event_name,
        schema_version=schema_version,
        payload_json=json.dumps(payload or {}),
        status="pending",
    )
    # Savepoint: a duplicate id discards only the outbox row, never the
    # domain change it describes. Callers keep their own commit.
    try:
        with db.begin_nested():
            db.add(row)
            db.flush()
    except IntegrityError:
        return False
    return True


def consume(db, handler, *, batch: int = 50) -> dict:
    """Deliver pending outbox rows to handler exactly once per event_id.

    Claims each row pending→processing with an atomic predicate, calls
    handler(event_id, event_name, payload), then marks done. A second
    consumer (or replay) sees status != pending and skips: replay
    deduplication. Returns {delivered, failed}.
    """
    from ..models.admin_tail import OutboxEvent

    delivered, failed = 0, 0
    rows = db.query(OutboxEvent).filter(OutboxEvent.status == "pending").order_by(OutboxEvent.id.asc()).limit(batch).all()
    for row in rows:
        claimed = (
            db.query(OutboxEvent)
            .filter(OutboxEvent.id == row.id, OutboxEvent.status == "pending")
            .update({"status": "processing"}, synchronize_session=False)
        )
        db.flush()
        if not claimed:
            continue
        try:
            payload = json.loads(row.payload_json or "{}")
        except Exception:
            payload = {}
        try:
            handler(row.event_id, row.event_name, payload)
        except Exception:
            db.query(OutboxEvent).filter(OutboxEvent.id == row.id).update(
                {"status": "failed"}, synchronize_session=False
            )
            db.flush()
            failed += 1
            continue
        db.query(OutboxEvent).filter(OutboxEvent.id == row.id).update(
            {"status": "done"}, synchronize_session=False
        )
        db.flush()
        delivered += 1
    db.commit()
    return {"delivered": delivered, "failed": failed}
