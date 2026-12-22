"""N1: Telegram linking by one-time code."""

import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.db import create_session
from src.models.user_telegram import UserTelegramConfig
from src.telegram_bot import JobSearchBot

OUTDATED = "This link is outdated, create a new one in CareerOS"


@pytest.fixture(autouse=True)
def no_network():
    config = {"alerts": {"telegram": {"bot_username": "careeros_bot"}}, "user": {"name": "Test User"}}
    with (
        patch("src.api.routes.telegram.load_config", return_value=config),
        patch("src.telegram_bot.load_config", return_value=config),
        patch(
            "src.alerts.telegram.TelegramAlerter.send_connection_confirmation",
            new_callable=AsyncMock,
        ),
    ):
        yield


def _start(arg: str, chat_id: int = 111) -> AsyncMock:
    update = MagicMock()
    update.effective_chat.id = chat_id
    update.message.reply_text = AsyncMock()
    context = MagicMock()
    context.args = [arg]
    asyncio.run(JobSearchBot().start_command(update, context))
    return update.message.reply_text


def _new_code(client) -> str:
    response = client.get("/telegram/deep-link")
    assert response.status_code == 200
    return response.json()["deep_link"].split("?start=", 1)[1]


def _config(user_id: int):
    db = create_session()
    try:
        return db.query(UserTelegramConfig).filter_by(user_id=user_id).first()
    finally:
        db.close()


def test_user_prefix_links_nothing(client):
    reply = _start(f"user_{client.user_id}")

    assert _config(client.user_id) is None
    reply.assert_awaited_once_with(OUTDATED)
    status_link = client.get("/telegram/status").json()["deep_link"]
    assert status_link is None


def test_code_links_once(client):
    arg = _new_code(client)
    assert arg.startswith("link_")
    assert len(arg) <= 64  # Telegram start parameter limit

    _start(arg, chat_id=111)

    config = _config(client.user_id)
    assert config.connected is True
    assert config.chat_id == "111"
    assert config.connected_at is not None
    assert config.notifications_enabled is True
    assert config.digest_enabled is True


def test_code_second_use_fails(client):
    arg = _new_code(client)
    _start(arg, chat_id=111)

    reply = _start(arg, chat_id=222)

    assert _config(client.user_id).chat_id == "111"
    reply.assert_awaited_once()


def test_expired_code_fails(client):
    from src.models.telegram_link_code import TelegramLinkCode

    arg = _new_code(client)
    db = create_session()
    row = db.query(TelegramLinkCode).one()
    assert arg.removeprefix("link_") not in row.code_hash
    row.expires_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=1)
    db.commit()
    db.close()

    reply = _start(arg)

    assert _config(client.user_id) is None
    reply.assert_awaited_once()
