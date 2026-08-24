from typing import List, Dict

from ..config import load_config


class TelegramAlerter:
    def __init__(self):
        config = load_config()
        tg = config.get("alerts", {}).get("telegram", {})
        self.enabled = tg.get("enabled", False)
        self.bot_token = tg.get("bot_token", "")
        self.chat_id = tg.get("chat_id", "")

    async def send_new_jobs(self, jobs: List[Dict]):
        if not self.enabled or not self.bot_token or not self.chat_id:
            return

        from telegram import Bot

        bot = Bot(token=self.bot_token)
        message = f"*New Job Matches: {len(jobs)}*\n\n"

        for i, job in enumerate(jobs[:10], 1):
            message += f"*{i}. {job.get('title', '')}*\n"
            message += f"  {job.get('company', '')}\n"
            message += f"  {job.get('location', '')}\n"
            message += f"  [View]({job.get('url', '')})\n\n"

        if len(jobs) > 10:
            message += f"... and {len(jobs) - 10} more"

        await bot.send_message(chat_id=self.chat_id, text=message, parse_mode="Markdown")

    async def send_application_status(self, job: Dict, status: str):
        if not self.enabled or not self.bot_token or not self.chat_id:
            return

        from telegram import Bot

        bot = Bot(token=self.bot_token)
        message = f"*Application {status}*\n\n"
        message += f"*{job.get('title', '')}*\n"
        message += f"  {job.get('company', '')}\n"

        await bot.send_message(chat_id=self.chat_id, text=message, parse_mode="Markdown")

    async def send_daily_summary(self, stats: dict):
        if not self.enabled or not self.bot_token or not self.chat_id:
            return

        from telegram import Bot

        bot = Bot(token=self.bot_token)
        message = "*Daily Job Search Summary*\n\n"
        message += f"Jobs Found: {stats.get('jobs_found', 0)}\n"
        message += f"Matched: {stats.get('matched', 0)}\n"
        message += f"Applied: {stats.get('applied', 0)}\n"
        message += f"Failed: {stats.get('failed', 0)}\n"

        await bot.send_message(chat_id=self.chat_id, text=message, parse_mode="Markdown")
