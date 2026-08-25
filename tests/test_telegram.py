"""Tests for telegram module."""
import pytest
from unittest.mock import patch, AsyncMock, MagicMock


class TestTelegramAlerter:
    """Tests for Telegram alerter."""

    @pytest.mark.asyncio
    async def test_send_new_jobs_disabled(self):
        from src.alerts.telegram import TelegramAlerter

        with patch("src.alerts.telegram.load_config") as mock_config:
            mock_config.return_value = {
                "alerts": {"telegram": {"enabled": False}}
            }
            alerter = TelegramAlerter()
            result = await alerter.send_new_jobs([])
            assert result is None

    @pytest.mark.asyncio
    async def test_send_daily_summary(self):
        from src.alerts.telegram import TelegramAlerter

        with patch("src.alerts.telegram.load_config") as mock_config:
            mock_config.return_value = {
                "alerts": {
                    "telegram": {
                        "enabled": True,
                        "bot_token": "test-token",
                        "chat_id": "123",
                    }
                }
            }
            alerter = TelegramAlerter()
            with patch("telegram.Bot") as mock_bot:
                mock_bot_instance = AsyncMock()
                mock_bot.return_value = mock_bot_instance
                await alerter.send_daily_summary({"jobs_found": 10, "matched": 5})
                mock_bot_instance.send_message.assert_called_once()
