"""P1: cover letters only ever use the requesting user's details."""

from pathlib import Path

import pytest

from src.apply.cover_letter import CoverLetterGenerator
from src.db import create_session, get_engine
from src.models.base import Base
from src.models.candidate import CandidateProfile
from src.models.user import User

JOB = {"title": "AI Engineer", "company": "SameCo", "location": "Remote", "description": "python"}


@pytest.fixture
def two_users(tmp_path, monkeypatch):
    monkeypatch.setattr(CoverLetterGenerator, "OUTPUT_DIR", tmp_path / "cover_letters")
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = create_session()
    ids = []
    for tag, phone in (("alice", "+1111111111"), ("bob", "+2222222222")):
        user = User(email=f"{tag}@example.com", username=tag, hashed_password="x")
        db.add(user)
        db.flush()
        db.add(CandidateProfile(user_id=user.id, name=f"{tag} name", email=f"{tag}@example.com", phone=phone))
        ids.append(user.id)
    db.commit()
    db.close()
    return ids


def test_letter_never_contains_other_users_contact(two_users):
    alice, bob = two_users
    path = CoverLetterGenerator().generate(JOB, user_id=bob, application_id=1)
    text = Path(path).read_text(encoding="utf-8")
    assert "bob@example.com" in text and "+2222222222" in text
    assert "alice" not in text and "+1111111111" not in text


def test_no_hardcoded_owner_links(two_users):
    alice, _ = two_users
    path = CoverLetterGenerator().generate(JOB, user_id=alice, application_id=1)
    text = Path(path).read_text(encoding="utf-8")
    assert "Nobi004" not in text and "nobi004" not in text.lower()


def test_two_users_same_company_get_separate_files(two_users):
    alice, bob = two_users
    gen = CoverLetterGenerator()
    first = Path(gen.generate(JOB, user_id=alice, application_id=1))
    second = Path(gen.generate(JOB, user_id=bob, application_id=2))
    assert first != second
    assert (first.parent.name, first.name) == (str(alice), "1.txt")
    assert (second.parent.name, second.name) == (str(bob), "2.txt")
    assert "alice@example.com" in first.read_text(encoding="utf-8")
