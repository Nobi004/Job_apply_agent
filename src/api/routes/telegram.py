"""Telegram routes — connection management and settings."""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ...alerts.telegram import TelegramAlerter
from ...config import load_config
from ...models.telegram_link_code import TelegramLinkCode
from ...models.user_telegram import UserTelegramConfig
from ..deps import get_current_user_id, get_db

router = APIRouter(prefix="/telegram", tags=["telegram"])


class TelegramSettingsUpdate(BaseModel):
    notifications_enabled: bool | None = None
    digest_enabled: bool | None = None


class TelegramStatusResponse(BaseModel):
    connected: bool
    chat_id: str | None = None
    notifications_enabled: bool = True
    digest_enabled: bool = True
    connected_at: str | None = None
    deep_link: str | None = None


class TelegramDeepLinkResponse(BaseModel):
    deep_link: str
    bot_username: str
    instructions: str


def _get_or_create_config(db: Session, user_id: int) -> UserTelegramConfig:
    """Get or create Telegram config for user."""
    config = db.query(UserTelegramConfig).filter_by(user_id=user_id).first()
    if not config:
        config = UserTelegramConfig(user_id=user_id)
        db.add(config)
        db.flush()
    return config


@router.get("/status", response_model=TelegramStatusResponse)
def get_telegram_status(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get Telegram connection status for the current user."""
    config = db.query(UserTelegramConfig).filter_by(user_id=user_id).first()

    if not config or not config.connected:
        # Links carry a one-time code, so only /deep-link creates them.
        return TelegramStatusResponse(connected=False)

    return TelegramStatusResponse(
        connected=True,
        chat_id=config.chat_id,
        notifications_enabled=config.notifications_enabled,
        digest_enabled=config.digest_enabled,
        connected_at=config.connected_at.isoformat() if config.connected_at else None,
    )


@router.get("/deep-link", response_model=TelegramDeepLinkResponse)
def get_deep_link(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Generate a Telegram deep link for connecting the bot.

    The link opens Telegram and sends /start link_{code} to the bot. The code
    works once, for 10 minutes; only its SHA-256 hash is stored.
    """
    app_config = load_config()
    bot_username = app_config.get("alerts", {}).get("telegram", {}).get("bot_username", "")

    if not bot_username:
        raise HTTPException(
            status_code=503,
            detail="Telegram bot username not configured. Set TELEGRAM_BOT_USERNAME in .env",
        )

    code = secrets.token_urlsafe(32)
    db.add(
        TelegramLinkCode(
            user_id=user_id,
            code_hash=hashlib.sha256(code.encode()).hexdigest(),
            expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=10),
        )
    )
    db.commit()
    deep_link = f"https://t.me/{bot_username}?start=link_{code}"

    return TelegramDeepLinkResponse(
        deep_link=deep_link,
        bot_username=bot_username,
        instructions=(
            "1. Click the deep link above\n"
            "2. Telegram will open and send /start to the bot\n"
            "3. You'll receive a confirmation message\n"
            "4. Your account is now connected to CareerOS Telegram"
        ),
    )


@router.post("/disconnect")
def disconnect_telegram(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Disconnect Telegram from the current user's account."""
    config = db.query(UserTelegramConfig).filter_by(user_id=user_id).first()

    if not config or not config.connected:
        raise HTTPException(status_code=404, detail="Telegram not connected")

    config.connected = False
    config.chat_id = None
    config.connected_at = None
    db.commit()

    return {"status": "disconnected", "message": "Telegram disconnected successfully"}


@router.put("/settings")
def update_telegram_settings(
    data: TelegramSettingsUpdate,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Update Telegram notification settings."""
    config = _get_or_create_config(db, user_id)

    if not config.connected:
        raise HTTPException(
            status_code=400,
            detail="Telegram not connected. Use the deep link to connect first.",
        )

    if data.notifications_enabled is not None:
        config.notifications_enabled = data.notifications_enabled
    if data.digest_enabled is not None:
        config.digest_enabled = data.digest_enabled

    config.updated_at = datetime.now(timezone.utc)
    db.commit()

    return {
        "status": "updated",
        "notifications_enabled": config.notifications_enabled,
        "digest_enabled": config.digest_enabled,
    }


@router.post("/test")
async def test_telegram_connection(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Send a test message to verify Telegram connection."""
    config = db.query(UserTelegramConfig).filter_by(user_id=user_id, connected=True).first()

    if not config or not config.chat_id:
        raise HTTPException(
            status_code=400,
            detail="Telegram not connected. Use the deep link to connect first.",
        )

    alerter = TelegramAlerter()
    sent = await alerter.send_test_message(config.chat_id)

    if sent:
        return {"status": "sent", "message": "Test message sent successfully"}
    else:
        raise HTTPException(
            status_code=500,
            detail="Failed to send test message. Check bot configuration.",
        )


@router.post("/send-digest")
async def send_manual_digest(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Manually trigger a digest send for the latest search run."""
    from ...alerts.personalized_digest import PersonalizedDigest
    from ...models.job import Job
    from ...models.search_run import SearchRun
    from ...models.user_job_state import UserJobState

    config = db.query(UserTelegramConfig).filter_by(user_id=user_id, connected=True).first()

    if not config or not config.chat_id:
        raise HTTPException(
            status_code=400,
            detail="Telegram not connected",
        )

    # Get latest search run
    search_run = (
        db.query(SearchRun)
        .filter_by(user_id=user_id, status="completed")
        .order_by(SearchRun.completed_at.desc())
        .first()
    )

    if not search_run:
        raise HTTPException(status_code=404, detail="No completed search runs found")

    # Get matched jobs from UserJobState
    states = db.query(UserJobState).filter_by(user_id=user_id).all()
    jobs = []
    for state in states:
        job = db.query(Job).filter_by(id=state.job_id).first()
        if job:
            jobs.append(
                {
                    "id": job.id,
                    "title": job.title,
                    "company": job.company_name or "Unknown",
                    "location": job.location or "",
                    "url": job.url or "",
                    "match_score": getattr(state, "match_score", 0) or 0,
                    "remote": getattr(job, "remote", False),
                }
            )

    if not jobs:
        raise HTTPException(status_code=404, detail="No jobs found for digest")

    digest = PersonalizedDigest()
    message = digest.build(search_run, jobs)

    alerter = TelegramAlerter()
    sent = await alerter.send_digest(config.chat_id, message)

    if sent:
        return {"status": "sent", "message": "Digest sent successfully", "jobs_count": len(jobs)}
    else:
        raise HTTPException(status_code=500, detail="Failed to send digest")
