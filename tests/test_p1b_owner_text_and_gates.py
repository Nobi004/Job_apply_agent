"""P1b: no owner-specific letter text; connector and Telegram use the requesting user only."""

import logging
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.apply.cover_letter import CoverLetterGenerator
from src.db import create_session, get_engine
from src.integrations.services import IntegrationServiceError, svc_generate_cover_letter
from src.models.application import Application, ApplicationStatus
from src.models.base import Base
from src.models.candidate import CandidateProfile
from src.models.job import Job
from src.models.user import User
from src.models.user_telegram import UserTelegramConfig

JOB = {"title": "AI Engineer", "company": "SameCo", "location": "Remote", "description": "python agent eval"}


@pytest.fixture
def seeded(tmp_path, monkeypatch):
    """Two users with profiles, one without; each has an application for one job."""
    monkeypatch.setattr(CoverLetterGenerator, "OUTPUT_DIR", tmp_path / "cover_letters")
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = create_session()
    job = Job(title="Dev", company_name="Co", source="t", url="https://example.com/p1b", description="python")
    db.add(job)
    db.flush()
    data = {"job": job.id}
    for tag, summary in (
        ("alice", "Alice builds payment APIs."),
        ("bob", "Bob designs data pipelines."),
        ("nop", None),
    ):
        user = User(email=f"{tag}@example.com", username=tag, hashed_password="x")
        db.add(user)
        db.flush()
        if summary:
            db.add(CandidateProfile(user_id=user.id, name=f"{tag} name", email=f"{tag}@example.com", summary=summary))
        row = Application(
            job_id=job.id,
            user_id=user.id,
            status=ApplicationStatus.DISCOVERED,
            created_at=datetime.now(timezone.utc),
        )
        db.add(row)
        db.flush()
        data[tag] = (user.id, row.id)
    db.commit()
    db.close()
    return data


def _letter(user_id, application_id=1):
    path = CoverLetterGenerator().generate(JOB, user_id=user_id, application_id=application_id)
    return Path(path).read_text(encoding="utf-8")


def test_template_has_no_owner_location(seeded):
    text = _letter(seeded["alice"][0])
    for owner_text in ("Bangladesh", "LangGraph", "Driftgate", "Voice Mind", "AURA", "past year"):
        assert owner_text not in text


def test_letter_uses_only_requesting_user_fields(seeded):
    alice = _letter(seeded["alice"][0], 1)
    bob = _letter(seeded["bob"][0], 2)
    assert "Alice builds payment APIs." in alice and "Bob designs data pipelines." not in alice
    assert "Bob designs data pipelines." in bob and "Alice builds payment APIs." not in bob


def test_connector_cover_letter_never_calls_resume_generator(seeded):
    user_id, app_id = seeded["alice"]
    db = create_session()
    with patch("src.apply.resume_generator.ResumeGenerator", side_effect=AssertionError("called")) as resume:
        result = svc_generate_cover_letter(db, user_id=user_id, application_id=app_id)
    db.close()
    resume.assert_not_called()
    assert "Alice builds payment APIs." in Path(result["cover_letter_path"]).read_text(encoding="utf-8")


def test_connector_cover_letter_without_profile_returns_error(seeded):
    user_id, app_id = seeded["nop"]
    db = create_session()
    with patch("src.apply.resume_generator.ResumeGenerator") as resume:
        with pytest.raises(IntegrationServiceError, match="profile"):
            svc_generate_cover_letter(db, user_id=user_id, application_id=app_id)
    db.close()
    resume.assert_not_called()


def _apply_update(chat_id):
    update = MagicMock()
    update.effective_chat.id = chat_id
    update.message.reply_text = AsyncMock()
    return update


def _bot():
    from src.telegram_bot import JobSearchBot

    bot = JobSearchBot.__new__(JobSearchBot)
    bot.config = {"user": {"name": "Owner", "email": "o@x", "phone": "1", "location": "Ownerland"}}
    return bot


async def test_telegram_apply_passes_user_id(seeded, caplog):
    user_id = seeded["bob"][0]
    db = create_session()
    db.add(UserTelegramConfig(user_id=user_id, chat_id="555", connected=True))
    db.commit()
    db.close()
    update = _apply_update(555)
    context = MagicMock(args=[str(seeded["job"])])

    with (
        patch("src.telegram_bot.CoverLetterGenerator.generate", autospec=True, return_value="letter.txt") as gen,
        patch("src.apply.resume_generator.ResumeGenerator.generate", return_value={}) as resume,
        caplog.at_level(logging.ERROR),
    ):
        await _bot().apply_command(update, context)

    assert gen.call_args.kwargs["user_id"] == user_id
    assert gen.call_args.args[1]["company"] == "Co"
    resume.assert_not_called()
    assert "TypeError" not in caplog.text and "Cover letter error" not in caplog.text
    assert "Ownerland" not in update.message.reply_text.call_args.args[0]


async def test_telegram_apply_real_generator(seeded):
    user_id = seeded["bob"][0]
    db = create_session()
    db.add(UserTelegramConfig(user_id=user_id, chat_id="555", connected=True))
    db.commit()
    db.close()
    update = _apply_update(555)

    with patch("src.apply.resume_generator.ResumeGenerator.generate", return_value={}):
        await _bot().apply_command(update, MagicMock(args=[str(seeded["job"])]))

    assert "Cover Letter:" in update.message.reply_text.call_args.args[0]


async def test_telegram_apply_unlinked_chat_generates_nothing(seeded):
    update = _apply_update(999)
    with patch("src.telegram_bot.CoverLetterGenerator.generate") as gen:
        await _bot().apply_command(update, MagicMock(args=[str(seeded["job"])]))
    gen.assert_not_called()
    assert "link" in update.message.reply_text.call_args.args[0].lower()
