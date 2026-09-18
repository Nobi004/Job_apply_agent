"""Kill switches — in-memory for sprint (durable table in Phase 3)."""

from __future__ import annotations

_pauses: dict[str, dict] = {}


def set_pause(scope: str, paused: bool, reason: str = "", actor: str = "") -> dict:
    _pauses[scope] = {"paused": paused, "reason": reason, "actor": actor}
    return {"scope": scope, **_pauses[scope]}


def is_paused(scope: str) -> bool:
    return bool(_pauses.get(scope, {}).get("paused", False))


def all_pauses() -> dict:
    return dict(_pauses)
