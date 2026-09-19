"""Unified staff audit records: actor (staff) vs subject (user, nullable)."""

from __future__ import annotations

import json


def audit_event(
    db,
    *,
    staff_id: int | None,
    subject_user_id: int | None,
    action: str,
    resource: str = "admin",
    resource_id: str | None = None,
    reason: str = "",
    result: str = "",
    ip: str = "",
):
    """Persist one audit row in the caller's transaction.

    Raises on failure so the associated sensitive action cannot complete
    silently without its audit record.
    """
    from ..models.user import AuditLog

    details = json.dumps(
        {
            "actor": f"staff:{staff_id}" if staff_id is not None else "system",
            "reason": reason,
            "result": result,
        }
    )[:1000]
    db.add(
        AuditLog(
            user_id=subject_user_id,
            action=action,
            resource=resource,
            resource_id=resource_id,
            details=details,
            ip_address=ip,
        )
    )
    db.flush()
