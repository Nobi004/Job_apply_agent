"""Kill switches — durable PauseState rows with in-memory fallback.

Workers in separate processes MUST read through is_paused_db (database),
never the in-process mirror alone.
"""

from __future__ import annotations

SUPPORTED_SCOPES = frozenset({"submissions", "outreach", "generation", "ingestion"})


class PauseActive(Exception):
    """Raised when a governed side effect is attempted while paused."""


_pauses: dict[str, dict] = {}


def set_pause(scope: str, paused: bool, reason: str = "", actor: str = "") -> dict:
    _pauses[scope] = {"paused": paused, "reason": reason, "actor": actor}
    return {"scope": scope, **_pauses[scope]}


def is_paused(scope: str) -> bool:
    return bool(_pauses.get(scope, {}).get("paused", False))


def all_pauses() -> dict:
    return dict(_pauses)


def is_paused_db(db, scope: str) -> bool:
    """Durable check: the PauseState row is authoritative.

    Absence of a row means "not paused". Process memory is consulted only
    when the database itself cannot be read — a missing row must never
    inherit a stale in-process value (e.g. after a schema reset).
    """
    try:
        from ..models.admin_cases import PauseState

        row = db.query(PauseState).filter(PauseState.scope == scope).first()
    except Exception:
        return is_paused(scope)
    if row is None:
        return False
    return bool(row.paused)


def require_unpaused(db, scope: str) -> None:
    if scope not in SUPPORTED_SCOPES:
        raise ValueError(f"Unknown pause scope: {scope}")
    if is_paused_db(db, scope):
        raise PauseActive(f"paused:{scope}")


def is_paused_db_strict(db, scope: str) -> bool:
    """Fail-closed check: DB errors raise PauseActive instead of falling back."""
    from ..models.admin_cases import PauseState

    row = db.query(PauseState).filter(PauseState.scope == scope).first()
    if row is None:
        return False
    return bool(row.paused)


def require_unpaused_strict(db, scope: str) -> None:
    if scope not in SUPPORTED_SCOPES:
        raise ValueError(f"Unknown pause scope: {scope}")
    try:
        paused = is_paused_db_strict(db, scope)
    except Exception as e:
        raise PauseActive(f"pause-unavailable:{scope}") from e
    if paused:
        raise PauseActive(f"paused:{scope}")


def set_pause_db(db, scope: str, paused: bool, reason: str = "", actor: str = "") -> dict:
    """Write-through: durable row first, then process mirror."""
    from datetime import datetime, timezone

    from ..models.admin_cases import PauseState

    if scope not in SUPPORTED_SCOPES:
        raise ValueError(f"Unknown pause scope: {scope}")
    row = db.query(PauseState).filter(PauseState.scope == scope).first()
    if not row:
        row = PauseState(scope=scope)
        db.add(row)
    row.paused = 1 if paused else 0
    row.reason = reason
    row.actor = actor
    row.updated_at = datetime.now(timezone.utc)
    db.commit()
    set_pause(scope, paused, reason, actor=actor)
    return {"scope": scope, "paused": paused}
