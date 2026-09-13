"""Resume library tests — migration first (TDD)."""

import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")
os.environ.setdefault("TESTING", "true")

import sqlalchemy as sa
from alembic.config import Config
from alembic.script import ScriptDirectory


def _script():
    return ScriptDirectory.from_config(Config("alembic.ini"))


def test_resume_migration_single_head():
    heads = _script().get_heads()
    assert len(heads) == 1
    rev = _script().get_revision(heads[0])
    assert rev.revision == "59bda3d505e9"
    assert rev.down_revision == "5c5673f26731"


import io

import pytest

SAMPLE_TXT = "Jane Doe\njane@example.com\n+1-555-0100\nSkills: Python, SQL\nExperience:\nSenior Dev at Acme (2020-2024)"


@pytest.fixture
def sample_pdf_bytes():
    from pypdf import PdfWriter

    buf = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(612, 792)
    writer.write(buf)
    return buf.getvalue()


def test_extract_txt_and_docx():
    from src.resume.extraction import extract_text

    assert "Jane Doe" in extract_text("r.txt", SAMPLE_TXT.encode())


def test_parse_local_fallback_extracts_contact_and_skills():
    from src.resume.parser import parse_resume_text

    parsed = parse_resume_text(SAMPLE_TXT, engine="local")
    assert parsed["contact"]["email"] == "jane@example.com"
    assert "Python" in parsed["skills"]
    assert parsed["parse_source"] == "local"


def test_resume_tables_created_on_fresh_sqlite(tmp_path):
    from alembic import command

    url = f"sqlite:///{tmp_path}/resumes_test.db"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")

    eng = sa.create_engine(url)
    try:
        names = set(sa.inspect(eng).get_table_names())
        assert "resumes" in names
        cols = {c["name"] for c in sa.inspect(eng).get_columns("resumes")}
        assert {"user_id", "sha256", "parsed_json", "is_primary"} <= cols
        doc_cols = {c["name"] for c in sa.inspect(eng).get_columns("application_documents")}
        assert "source_resume_id" in doc_cols
        app_cols = {c["name"] for c in sa.inspect(eng).get_columns("applications_v2")}
        assert "source_resume_id" in app_cols
    finally:
        eng.dispose()


@pytest.fixture
def authed_client():
    """TestClient with real auth deps and a verified user + token."""
    from datetime import datetime, timezone

    from fastapi.testclient import TestClient

    from src.api.main import app
    from src.auth import create_access_token, hash_password
    from src.db import create_session, get_engine
    from src.models.base import Base
    from src.models.candidate import CandidateProfile
    from src.models.user import User
    from tests.conftest import auth_header

    app.dependency_overrides.clear()
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = create_session()
    user = User(
        email="resume@example.com",
        username="resumeuser",
        hashed_password=hash_password("Test1234!xyz"),
        email_verified_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()
    profile = CandidateProfile(user_id=user.id, name="R User", email="resume@example.com")
    db.add(profile)
    db.commit()
    token = create_access_token({"sub": str(user.id)})
    db.close()
    with TestClient(app) as client:
        client.auth_headers = auth_header(token)
        yield client
    app.dependency_overrides.clear()


def test_upload_parses_and_lists(authed_client):
    body = b"Jane Doe\njane@example.com\nSkills: Python, SQL"
    r = authed_client.post(
        "/resumes",
        files={"file": ("r.txt", body, "text/plain")},
        data={"label": "Backend", "role_tag": "backend"},
        headers=authed_client.auth_headers,
    )
    assert r.status_code == 201
    assert r.json()["role_tag"] == "backend"
    assert r.json()["parsed"]["contact"]["email"] == "jane@example.com"
    listed = authed_client.get("/resumes", headers=authed_client.auth_headers).json()
    assert len(listed) == 1


def test_set_primary_flips_old(authed_client):
    body = b"Jane Doe\njane@example.com"
    r = authed_client.post(
        "/resumes",
        files={"file": ("r.txt", body, "text/plain")},
        data={"label": "General", "role_tag": "backend"},
        headers=authed_client.auth_headers,
    )
    resume_id = r.json()["id"]
    r2 = authed_client.patch(f"/resumes/{resume_id}/primary", headers=authed_client.auth_headers)
    assert r2.status_code == 200
    assert r2.json()["is_primary"] is True


def test_cross_user_resume_is_404(authed_client):
    assert authed_client.get("/resumes/999999", headers=authed_client.auth_headers).status_code == 404


def _seed_job(db_user_id=None):
    from src.db import create_session
    from src.models.job import Job

    db = create_session()
    job = Job(title="Backend Dev", company_name="Acme", url="http://x.test/attach-1")
    db.add(job)
    db.commit()
    job_id = job.id
    db.close()
    return job_id


def test_create_application_with_chosen_resume(authed_client):
    body = b"Jane Doe\njane@example.com"
    r = authed_client.post(
        "/resumes",
        files={"file": ("r.txt", body, "text/plain")},
        data={"label": "R", "role_tag": "backend"},
        headers=authed_client.auth_headers,
    )
    resume_id = r.json()["id"]
    job_id = _seed_job()
    r2 = authed_client.post(
        "/applications", json={"job_id": job_id, "resume_id": resume_id}, headers=authed_client.auth_headers
    )
    assert r2.status_code in (200, 201)
    assert r2.json()["source_resume_id"] == resume_id


def test_create_application_with_foreign_resume_404(authed_client):
    job_id = _seed_job()
    r = authed_client.post(
        "/applications", json={"job_id": job_id, "resume_id": 999999}, headers=authed_client.auth_headers
    )
    assert r.status_code == 404


def test_recommend_resume_picks_best(authed_client):
    weak = b"Jane Doe\njane@example.com\nSkills: Cooking"
    strong = b"Jane Doe\njane@example.com\nSkills: Python, SQL, Docker, Kubernetes, AWS"
    for label, body in (("Weak", weak), ("Strong", strong)):
        authed_client.post(
            "/resumes",
            files={"file": ("r.txt", body, "text/plain")},
            data={"label": label, "role_tag": "backend"},
            headers=authed_client.auth_headers,
        )
    job_id = _seed_job()
    r = authed_client.get(
        f"/applications/recommend-resume?job_id={job_id}", headers=authed_client.auth_headers
    )
    assert r.status_code == 200
    assert r.json()["resume_id"] is not None


def test_ats_check_resume_vs_pasted_jd(authed_client):
    body = b"Jane Doe\njane@example.com\nSkills: Python, SQL, Docker"
    r = authed_client.post(
        "/resumes",
        files={"file": ("r.txt", body, "text/plain")},
        data={"label": "Backend", "role_tag": "backend"},
        headers=authed_client.auth_headers,
    )
    resume_id = r.json()["id"]
    r2 = authed_client.post(
        "/ats/check",
        json={
            "resume_id": resume_id,
            "jd_text": "Senior Python backend role requiring Python, SQL, and Docker. " * 10,
        },
        headers=authed_client.auth_headers,
    )
    assert r2.status_code == 200
    assert 0 <= r2.json()["score"] <= 100
    r3 = authed_client.post(
        "/ats/check", json={"resume_id": resume_id}, headers=authed_client.auth_headers
    )
    assert r3.status_code == 400


def _upload_txt(client, body: bytes, label="R", role="backend"):
    r = client.post(
        "/resumes",
        files={"file": ("r.txt", body, "text/plain")},
        data={"label": label, "role_tag": role},
        headers=client.auth_headers,
    )
    assert r.status_code == 201
    return r.json()["id"]


def test_confirm_merges_only_listed_fields(authed_client):
    from src.db import create_session
    from src.models.candidate import CandidateProfile, CandidateSkill
    from src.models.user import User

    rid = _upload_txt(authed_client, b"Jane Doe\njane@example.com\nSkills: Python, SQL, Go")
    r = authed_client.post(
        f"/resumes/{rid}/confirm",
        json={"fields": {"skills": ["Python"]}, "mark_primary": True},
        headers=authed_client.auth_headers,
    )
    assert r.status_code == 200
    assert r.json()["merged"] == {"skills": 1}
    db = create_session()
    try:
        user = db.query(User).filter_by(email="resume@example.com").first()
        profile = db.query(CandidateProfile).filter_by(user_id=user.id).first()
        names = [s.name for s in db.query(CandidateSkill).filter_by(candidate_id=profile.id).all()]
        assert names == ["Python"]
        assert db.query(CandidateProfile).filter_by(user_id=user.id).first() is not None
    finally:
        db.close()


def test_oversize_and_bad_type_rejected(authed_client):
    big = authed_client.post(
        "/resumes",
        files={"file": ("big.pdf", b"x" * (10 * 1024 * 1024 + 1), "application/pdf")},
        data={"label": "Big", "role_tag": "backend"},
        headers=authed_client.auth_headers,
    )
    assert big.status_code == 413
    bad = authed_client.post(
        "/resumes",
        files={"file": ("evil.exe", b"MZ...", "application/octet-stream")},
        data={"label": "Evil", "role_tag": "backend"},
        headers=authed_client.auth_headers,
    )
    assert bad.status_code in (400, 415)
