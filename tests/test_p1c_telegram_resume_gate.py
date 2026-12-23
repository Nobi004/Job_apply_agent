"""P1c: Telegram /resume is gated by LEGACY_RESUME_GENERATOR_ENABLED."""
import asyncio
import os
from unittest.mock import AsyncMock, patch, MagicMock

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")

from src.telegram_bot import JobSearchBot

REFUSAL = "CV builder is being rebuilt. Use the cover letter from /apply for now."


def _run_resume(chat_id):
    """Run /resume 1 with the flag off and a job that exists."""
    update = MagicMock()
    update.effective_chat.id = chat_id
    update.message.reply_text = AsyncMock()
    context = MagicMock()
    context.args = ["1"]

    settings = MagicMock(legacy_resume_generator_enabled=False)
    with patch("src.config.get_settings", return_value=settings), \
         patch("src.telegram_bot.init_models"), \
         patch("src.telegram_bot.create_session") as create_session, \
         patch("src.telegram_bot.JobRepository") as job_repo, \
         patch("src.telegram_bot.ResumeGenerator",
               side_effect=AssertionError("ResumeGenerator called")) as generator:
        job_repo.return_value.to_dict.return_value = {"id": 1, "title": "Dev"}
        bot = JobSearchBot.__new__(JobSearchBot)
        asyncio.run(bot.resume_command(update, context))

    generator.assert_not_called()
    create_session.assert_not_called()
    update.message.reply_text.assert_awaited_once_with(REFUSAL)


def test_resume_refused_when_flag_off():
    _run_resume(chat_id=1001)


def test_resume_refused_for_unlinked_chat_too():
    # No UserTelegramConfig exists for this chat
    _run_resume(chat_id=999999)
