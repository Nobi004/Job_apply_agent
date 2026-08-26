"""Billing / subscription routes (mock Stripe)."""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ...db import init_models
from ...models.user import User, Subscription
from ..deps import get_db
from ..schemas.auth import SubscriptionResponse
from .auth import get_current_user

router = APIRouter(prefix="/billing", tags=["billing"])

PLANS = {
    "free": {"price": 0, "max_applications": 20},
    "pro": {"price": 29, "max_applications": 200},
    "enterprise": {"price": 99, "max_applications": 9999},
}


@router.get("/subscription", response_model=SubscriptionResponse)
def get_subscription(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get current subscription."""
    init_models()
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
    init_models()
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
    sub.current_period_start = datetime.utcnow()
    sub.current_period_end = datetime.utcnow() + timedelta(days=30)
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
    init_models()
    sub = db.query(Subscription).filter(Subscription.user_id == current_user.id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="No active subscription")
    sub.status = "canceled"
    db.commit()
    return {"status": "canceled", "plan": sub.plan}
