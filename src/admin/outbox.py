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
