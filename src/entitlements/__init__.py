"""Shared entitlement evaluation — one code path for customer guards and admin.

Evaluation order: restrictions, verification, plan/quota. Every result
carries the policy version, allowance/consumption/remaining, and denial
reasons so admin explanations always match customer behavior.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Dict, List

POLICY_VERSION = "entitlements.v1"
FREE_ALLOWANCE = 9999
METERED_ALLOWANCE = 20
KNOWN_METERS = {"resume.generated", "cover_letter.generated", "ats.scan_completed", "search.completed"}


def guard(db, user_id: int, feature: str, operation_key: str):
    """Reserve one unit or raise 429 with the denial reason.

    Called by customer execution paths BEFORE side effects. Records
    internal cost even while pricing is disabled (free mode).
    """
    from fastapi import HTTPException

    from ..admin.usage import QuotaExceeded, reserve

    from ..models.admin_ops import UsageOperation

    # Idempotent retry first: a prior reservation for this key wins over a
    # now-exhausted allowance, but a key owned by someone else conflicts.
    prior = db.query(UsageOperation).filter(UsageOperation.operation_key == operation_key).first()
    if prior is not None:
        if int(prior.user_id) != int(user_id) or str(prior.meter) != str(feature):
            raise HTTPException(status_code=409, detail="Operation key conflict")
        return prior
    decision = evaluate(db, user_id, feature)
    if not decision["enabled"]:
        raise HTTPException(
            status_code=429, detail={"message": "Quota or access check failed", "reasons": decision["reasons"]}
        )
    try:
        op, _created = reserve(
            db, user_id=user_id, meter=feature, operation_key=operation_key, units=1, allowance=decision["allowance"]
        )
    except QuotaExceeded:
        raise HTTPException(status_code=429, detail={"message": "Quota exhausted", "reasons": ["QUOTA_EXHAUSTED"]})
    except Exception as e:
        from ..admin.usage import KeyConflict as _KeyConflict

        if isinstance(e, _KeyConflict):
            raise HTTPException(status_code=409, detail="Operation key conflict")
        raise
    return op


def settle_success(db, operation_key: str) -> None:
    from ..admin.usage import consume

    consume(db, operation_key)


def settle_failure(db, operation_key: str) -> None:
    from ..admin.usage import release

    release(db, operation_key)


def _free_mode() -> bool:
    if os.getenv("ENVIRONMENT", "development") == "production":
        return True
    try:
        from ..config import get_settings

        return not bool(get_settings().billing_enabled)
    except Exception:
        return os.getenv("BILLING_ENABLED", "false").lower() != "true"


def _consumed(db, user_id: int, meter: str) -> int:
    from ..admin.usage import _live_units

    return _live_units(db, user_id=user_id, meter=meter)


def _rollout_excluded(db, feature: str) -> bool:
    """Latest rollout flag wins: {"enabled": false} removes the feature."""
    import json

    try:
        from ..models.admin_analytics import FlagVersion

        row = (
            db.query(FlagVersion)
            .filter(FlagVersion.flag == f"rollout.{feature}")
            .order_by(FlagVersion.version.desc())
            .first()
        )
        if row is None:
            return False
        return bool(json.loads(row.value_json or "{}").get("enabled", True)) is False
    except Exception:
        return False


def evaluate(db, user_id: int, feature: str) -> Dict[str, Any]:
    """Evaluate one feature for one user. Never raises for unknown users."""
    from ..models.user import User

    now = datetime.now(timezone.utc).isoformat()
    base: Dict[str, Any] = {
        "feature": feature,
        "visible": feature in KNOWN_METERS,
        "enabled": False,
        "reasons": [],
        "policy_version": POLICY_VERSION,
        "evaluated_at": now,
    }
    reasons: List[str] = []
    if feature not in KNOWN_METERS:
        base["reasons"].append("NOT_IN_PLAN")
        return base
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        base["reasons"].append("ACCOUNT_RESTRICTED")
        return base
    if not user.email_verified_at:
        reasons.append("EMAIL_UNVERIFIED")
    free = _free_mode()
    allowance = FREE_ALLOWANCE if free else METERED_ALLOWANCE
    consumed = 0 if reasons else _consumed(db, user_id, feature)
    remaining = max(0, allowance - consumed)
    if not reasons and remaining <= 0:
        reasons.append("QUOTA_EXHAUSTED")
    if not reasons and _rollout_excluded(db, feature):
        reasons.append("ROLLOUT_EXCLUDED")
    return {
        **base,
        "enabled": not reasons,
        "reasons": reasons,
        "base_grant": "free" if free else "plan",
        "allowance": allowance,
        "consumed": consumed,
        "remaining": remaining,
    }
