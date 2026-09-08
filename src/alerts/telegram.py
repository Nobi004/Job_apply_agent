import logging
from typing import Dict, List

from ..config import load_config

logger = logging.getLogger(__name__)


class TelegramAlerter:
    def __init__(self):
        config = load_config()
        tg = config.get("alerts", {}).get("telegram", {})
        self.enabled = tg.get("enabled", False)
        self.bot_token = tg.get("bot_token", "")
        self.chat_id = tg.get("chat_id", "")

    def _get_bot(self):
        from telegram import Bot

        return Bot(token=self.bot_token)

    async def _send(self, chat_id: str, message: str):
        if not self.bot_token:
            logger.warning("No bot token configured, cannot send Telegram message")
            return False
        try:
            bot = self._get_bot()
            await bot.send_message(chat_id=chat_id, text=message, parse_mode="Markdown")
            return True
        except Exception as e:
            logger.error("Failed to send Telegram message to %s: %s", chat_id, e)
            return False

    async def send_new_jobs(self, jobs: List[Dict]):
        if not self.enabled or not self.bot_token or not self.chat_id:
            return

        message = f"*New Job Matches: {len(jobs)}*\n\n"

        for i, job in enumerate(jobs[:10], 1):
            message += f"*{i}. {job.get('title', '')}*\n"
            message += f"  {job.get('company', '')}\n"
            message += f"  {job.get('location', '')}\n"
            message += f"  [View]({job.get('url', '')})\n\n"

        if len(jobs) > 10:
            message += f"... and {len(jobs) - 10} more"

        await self._send(self.chat_id, message)

    async def send_application_status(self, job: Dict, status: str):
        if not self.enabled or not self.bot_token or not self.chat_id:
            return

        message = f"*Application {status}*\n\n"
        message += f"*{job.get('title', '')}*\n"
        message += f"  {job.get('company', '')}\n"

        await self._send(self.chat_id, message)

    async def send_daily_summary(self, stats: dict):
        if not self.enabled or not self.bot_token or not self.chat_id:
            return

        message = "*Daily Job Search Summary*\n\n"
        message += f"Jobs Found: {stats.get('jobs_found', 0)}\n"
        message += f"Matched: {stats.get('matched', 0)}\n"
        message += f"Applied: {stats.get('applied', 0)}\n"
        message += f"Failed: {stats.get('failed', 0)}\n"

        await self._send(self.chat_id, message)

    async def send_digest(self, chat_id: str, message: str) -> bool:
        """Send a personalized digest to a specific user's chat.

        Args:
            chat_id: Telegram chat ID of the recipient.
            message: Formatted digest message (Markdown).
        """
        return await self._send(chat_id, message)  # type: ignore[no-any-return]

    async def send_connection_confirmation(self, chat_id: str, user_name: str = "") -> bool:
        """Send connection confirmation message."""
        greeting = f"Hello {user_name}!" if user_name else "Hello!"
        message = (
            f"{greeting}\n\n"
            "✅ *Connected to CareerOS!*\n\n"
            "You'll receive personalized job digests here based on your "
            "search preferences and profile.\n\n"
            "Use the web dashboard to manage your preferences, or "
            "ask me anything about your job search."
        )
        return await self._send(chat_id, message)  # type: ignore[no-any-return]

    async def send_test_message(self, chat_id: str) -> bool:
        """Send a test ping to verify connection."""
        message = (
            "🔔 *Test Message*\n\n"
            "CareerOS Telegram is connected and working!\n"
            "You'll receive job digests at your scheduled times."
        )
        return await self._send(chat_id, message)  # type: ignore[no-any-return]

    async def send_search_complete(self, chat_id: str, matched: int, discovered: int) -> bool:
        """Send brief search completion notification."""
        message = (
            f"🔍 *Search Complete*\n\n"
            f"Found {matched} strong matches from {discovered} discovered jobs.\n"
            f"Check the dashboard or your next digest for details."
        )
        return await self._send(chat_id, message)  # type: ignore[no-any-return]
