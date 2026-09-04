"""Notification preferences API routes — persistent DB storage."""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ...db import init_models
from ...models.notification import NotificationPreference
from ..deps import get_db, get_current_user_id

router = APIRouter(prefix="/notifications", tags=["notifications"])


class NotificationPrefsSchema(BaseModel):
    email_enabled: bool = False
    email_address: str = ""
    digest_frequency: str = "daily"
    webhook_enabled: bool = False
    webhook_url: str = ""
    webhook_type: str = "custom"
    notify_new_jobs: bool = True
    notify_applications: bool = True
    notify_followups: bool = True
    notify_errors: bool = True


class NotificationTestRequest(BaseModel):
    type: str
    recipient: str = ""


def _get_or_create_prefs(db: Session, user_id: int) -> NotificationPreference:
    """Get or create notification preferences for a user."""
    prefs = db.query(NotificationPreference).filter_by(user_id=user_id).first()
    if not prefs:
        prefs = NotificationPreference(user_id=user_id)
        db.add(prefs)
        db.commit()
        db.refresh(prefs)
    return prefs


def _prefs_to_dict(prefs: NotificationPreference) -> dict:
    return {
        "email_enabled": prefs.email_enabled,
        "email_address": prefs.email_address or "",
        "digest_frequency": prefs.digest_frequency or "daily",
        "webhook_enabled": prefs.webhook_enabled,
        "webhook_url": prefs.webhook_url or "",
        "webhook_type": prefs.webhook_type or "custom",
        "notify_new_jobs": prefs.notify_new_jobs,
        "notify_applications": prefs.notify_applications,
        "notify_followups": prefs.notify_followups,
        "notify_errors": prefs.notify_errors,
    }


@router.get("/preferences")
def get_preferences(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get notification preferences for current user."""
    init_models()
    prefs = _get_or_create_prefs(db, user_id)
    return _prefs_to_dict(prefs)


@router.put("/preferences")
def update_preferences(
    data: NotificationPrefsSchema,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Update notification preferences for current user."""
    init_models()
    prefs = _get_or_create_prefs(db, user_id)

    prefs.email_enabled = data.email_enabled
    prefs.email_address = data.email_address
    prefs.digest_frequency = data.digest_frequency
    prefs.webhook_enabled = data.webhook_enabled
    prefs.webhook_url = data.webhook_url
    prefs.webhook_type = data.webhook_type
    prefs.notify_new_jobs = data.notify_new_jobs
    prefs.notify_applications = data.notify_applications
    prefs.notify_followups = data.notify_followups
    prefs.notify_errors = data.notify_errors

    db.commit()
    db.refresh(prefs)
    return {"status": "updated", "preferences": _prefs_to_dict(prefs)}


@router.post("/test")
def test_notification(
    req: NotificationTestRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Send a test notification."""
    init_models()
    prefs = _get_or_create_prefs(db, user_id)

    if req.type == "email":
        from src.config import get_secret
        from src.notifications.email_service import EmailService
        service = EmailService(
            smtp_host="smtp.gmail.com",
            smtp_port=587,
            smtp_user=get_secret("SMTP_USER"),
            smtp_password=get_secret("SMTP_PASSWORD"),
            from_email=get_secret("EMAIL_FROM"),
        )
        result = service.send_notification(
            to=req.recipient or prefs.email_address,
            subject="CareerOS Test Notification",
            body="This is a test notification from CareerOS AI Agent.",
        )
        return result

    elif req.type == "webhook":
        from src.notifications.webhook import WebhookNotifier
        notifier = WebhookNotifier(
            webhook_url=prefs.webhook_url,
            webhook_type=prefs.webhook_type,
        )
        result = notifier.send(
            message="Test notification from CareerOS AI Agent",
            title="Test",
            level="info",
        )
        return result

    raise HTTPException(status_code=400, detail=f"Unknown notification type: {req.type}")


@router.get("/status")
def notification_status(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get notification system status for current user."""
    init_models()
    prefs = _get_or_create_prefs(db, user_id)
    return {
        "email_configured": bool(prefs.email_address),
        "webhook_configured": bool(prefs.webhook_url),
        "digest_frequency": prefs.digest_frequency,
    }
