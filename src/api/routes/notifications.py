"""Notification preferences API routes."""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, EmailStr

router = APIRouter(prefix="/notifications", tags=["notifications"])


class NotificationPreferences(BaseModel):
    email_enabled: bool = False
    email_address: str = ""
    digest_frequency: str = "daily"  # daily | weekly | none
    webhook_enabled: bool = False
    webhook_url: str = ""
    webhook_type: str = "slack"  # slack | discord | custom
    notify_new_jobs: bool = True
    notify_applications: bool = True
    notify_followups: bool = True
    notify_errors: bool = True


class NotificationTestRequest(BaseModel):
    type: str  # email | webhook
    recipient: str = ""


# In-memory store (replace with DB in production)
_preferences: Dict[str, NotificationPreferences] = {}


@router.get("/preferences")
def get_preferences():
    """Get notification preferences."""
    prefs = _preferences.get("default", NotificationPreferences())
    return prefs.model_dump()


@router.put("/preferences")
def update_preferences(prefs: NotificationPreferences):
    """Update notification preferences."""
    _preferences["default"] = prefs
    return {"status": "updated", "preferences": prefs.model_dump()}


@router.post("/test")
def test_notification(req: NotificationTestRequest):
    """Send a test notification."""
    from src.config import get_secret

    if req.type == "email":
        from src.notifications.email_service import EmailService, EmailMessage
        service = EmailService(
            smtp_host="smtp.gmail.com",
            smtp_port=587,
            smtp_user=get_secret("SMTP_USER"),
            smtp_password=get_secret("SMTP_PASSWORD"),
            from_email=get_secret("EMAIL_FROM"),
        )
        result = service.send_notification(
            to=req.recipient,
            subject="CareerOS Test Notification",
            body="This is a test notification from CareerOS AI Agent.",
        )
        return result

    elif req.type == "webhook":
        from src.notifications.webhook import WebhookNotifier
        prefs = _preferences.get("default", NotificationPreferences())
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
def notification_status():
    """Get notification system status."""
    prefs = _preferences.get("default", NotificationPreferences())
    return {
        "email_configured": bool(prefs.email_address),
        "webhook_configured": bool(prefs.webhook_url),
        "digest_frequency": prefs.digest_frequency,
    }
