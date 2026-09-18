"""Billing / subscription routes (mock Stripe — NEVER live in production).

Live safety (master plan 10.1): production always serves free unlimited mode,
even if BILLING_ENABLED=true is misconfigured. The mock is preserved for
future real-provider work: set BILLING_ENABLED=true outside production to
restore the prototype flow. No code is deleted.
"""

import logging
import os
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ...models.user import Subscription, User
from ..deps import get_current_user, get_db
from ..schemas.auth import SubscriptionResponse

logger = logging.getLogger("careeros.billing")

router = APIRouter(prefix="/billing", tags=["billing"])

FREE_MODE_MAX_APPLICATIONS = 9999

PLANS = {
    "free": {"price": 0, "max_applications": 20},
    "pro": {"price": 29, "max_applications": 200},
    "enterprise": {"price": 99, "max_applications": 9999},
}


def _billing_enabled() -> bool:
    """Reversible kill switch. False = free unlimited mode (no deletions).

    Production is ALWAYS free mode: the mock checkout must never run live.
    """
    env = os.getenv("ENVIRONMENT", "development")
    if env == "production":
        if os.getenv("BILLING_ENABLED", "false").lower() == "true":
            logger.warning("BILLING_ENABLED=true ignored in production — serving free mode")
        return False
    try:
        from ...config import get_settings

        return bool(get_settings().billing_enabled)
    except Exception:
        return os.getenv("BILLING_ENABLED", "false").lower() == "true"


def _free_mode_response() -> SubscriptionResponse:
    return SubscriptionResponse(
        plan="free",
        status="active",
        monthly_applications=0,
        max_applications_per_month=FREE_MODE_MAX_APPLICATIONS,
        price_monthly=0,
    )


@router.get("/subscription", response_model=SubscriptionResponse)
def get_subscription(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get current subscription."""
    if not _billing_enabled():
        return _free_mode_response()
    sub = db.query(Subscription).filter(Subscription.user_id == current_user.id).first()
    if not sub:
        sub = Subscription(user_id=current_user.id, plan="free", max_applications_per_month=20)
        db.add(sub)
        db.commit()
        db.refresh(sub)
    return SubscriptionResponse.model_validate(sub.__dict__)


@router.post("/subscribe", response_model=SubscriptionResponse)
def subscribe(
    plan: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Subscribe to a plan (mock Stripe checkout)."""
    if not _billing_enabled():
        raise HTTPException(status_code=410, detail="Billing disabled — free mode active")
    if plan not in PLANS:
        raise HTTPException(status_code=400, detail=f"Invalid plan: {plan}. Choose from: {list(PLANS.keys())}")

    plan_info = PLANS[plan]
    sub = db.query(Subscription).filter(Subscription.user_id == current_user.id).first()
    if not sub:
        sub = Subscription(user_id=current_user.id)
        db.add(sub)

    sub.plan = plan
    sub.status = "active"
    sub.max_applications_per_month = plan_info["max_applications"]
    sub.price_monthly = plan_info["price"]
    sub.current_period_start = datetime.now(timezone.utc)
    sub.current_period_end = datetime.now(timezone.utc) + timedelta(days=30)
    sub.stripe_subscription_id = f"sub_mock_{current_user.id}_{plan}"
    sub.stripe_customer_id = f"cus_mock_{current_user.id}"

    db.commit()
    db.refresh(sub)
    return SubscriptionResponse.model_validate(sub.__dict__)


@router.post("/cancel")
def cancel_subscription(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Cancel current subscription."""
    if not _billing_enabled():
        raise HTTPException(status_code=410, detail="Billing disabled — free mode active")
    sub = db.query(Subscription).filter(Subscription.user_id == current_user.id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="No active subscription")
    sub.status = "canceled"
    db.commit()
    return {"status": "canceled", "plan": sub.plan}
