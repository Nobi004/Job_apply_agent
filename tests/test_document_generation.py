"""B4: Document generation and download tests.

Tests resume generation, cover letter generation, and download endpoints.
"""

import os
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")

from fastapi.testclient import TestClient

from src.api.deps import get_current_candidate_id, get_current_user, get_current_user_id, get_db
from src.api.main import app
from src.auth import create_access_token, hash_password
from src.config import get_settings
from src.db import create_session, get_engine
from src.models.application import Application, ApplicationStatus
from src.models.base import Base
from src.models.candidate import CandidateProfile
from src.models.job import Job
from src.models.user import Subscription, User


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _setup():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    db = create_session()
    user = User(
        email="doc@example.com",
        username="docuser",
        hashed_password=hash_password("test123"),
        full_name="Doc User",
        is_active=True,
        email_verified_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()

    sub = Subscription(user_id=user.id, plan="free", max_applications_per_month=100)
    db.add(sub)

    profile = CandidateProfile(user_id=user.id, name="Doc User", email="doc@example.com")
    db.add(profile)
    db.flush()

    job = Job(
        title="Python Developer",
        company_name="DocCo",
        source="RemoteOKScraper",
        url="https://example.com/doc1",
        description="Python, FastAPI",
    )
    db.add(job)
    db.commit()

    user_id = user.id
    profile_id = profile.id
    job_id = job.id
    db.close()

    token = create_access_token({"sub": str(user_id), "email": "doc@example.com"})

    def override_get_current_user():
        db = create_session()
        u = db.query(User).filter(User.id == user_id).first()
        db.close()
        return u

    def override_get_current_user_id():
        return user_id

    def override_get_current_candidate_id():
        return profile_id

    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[get_current_user_id] = override_get_current_user_id
    app.dependency_overrides[get_current_candidate_id] = override_get_current_candidate_id
    app.dependency_overrides[get_db] = get_db

    client = TestClient(app)
    return client, token, user_id, job_id


@pytest.fixture(autouse=True)
def cleanup():
    yield
    app.dependency_overrides.clear()


class TestCoverLetterGeneration:
    def test_template_engine(self):
        client, token, user_id, job_id = _setup()

        r = client.post(
            "/applications",
            json={"job_id": job_id, "notes": ""},
            headers=_auth(token),
        )
        app_id = r.json()["id"]

        mock_generator = MagicMock()
        mock_generator.generate.return_value = "/data/cover_letters/cover_letter_DocCo.txt"

        with patch("src.apply.cover_letter.CoverLetterGenerator") as MockCL:
            MockCL.return_value = mock_generator
            with patch("os.path.exists", return_value=True):
                r = client.post(
                    f"/applications/{app_id}/generate-cover-letter?engine=template",
                    headers=_auth(token),
                )

        assert r.status_code == 200
        data = r.json()
        assert data["cover_letter_path"] is not None

    def test_evidence_engine(self):
        client, token, user_id, job_id = _setup()

        r = client.post(
            "/applications",
            json={"job_id": job_id, "notes": ""},
            headers=_auth(token),
        )
        app_id = r.json()["id"]

        mock_engine = MagicMock()
        mock_engine.generate.return_value = "Dear Hiring Manager,\n\nI am writing..."

        with patch("src.apply.cover_letter_engine.CoverLetterEvidenceEngine") as MockE:
            MockE.return_value = mock_engine
            with patch("src.apply.cover_letter_engine.EvidenceStore") as MockStore:
                MockStore.return_value = MagicMock()
                r = client.post(
                    f"/applications/{app_id}/generate-cover-letter?engine=evidence",
                    headers=_auth(token),
                )

        assert r.status_code == 200
        data = r.json()
        assert data["cover_letter_path"] is not None


class TestResumeGeneration:
    def test_generate_resume(self):
        client, token, user_id, job_id = _setup()

        r = client.post(
            "/applications",
            json={"job_id": job_id, "notes": ""},
            headers=_auth(token),
        )
        app_id = r.json()["id"]

        mock_generator = MagicMock()
        mock_generator.generate.return_value = {
            "docx": "/data/resumes/doc_user.docx",
            "pdf": "/data/resumes/doc_user.pdf",
        }

        with patch("src.apply.resume_generator.ResumeGenerator") as MockRG:
            MockRG.return_value = mock_generator
            enabled = patch.object(get_settings(), "legacy_resume_generator_enabled", True)
            with enabled, patch("os.path.exists", return_value=True):
                r = client.post(
                    f"/applications/{app_id}/generate-resume",
                    headers=_auth(token),
                )

        assert r.status_code == 200
        data = r.json()
        assert data["resume_path"] is not None


class TestDocumentDownload:
    def test_download_resume(self):
        client, token, user_id, job_id = _setup()

        db = create_session()
        app_obj = Application(
            user_id=user_id,
            job_id=job_id,
            status=ApplicationStatus.SUBMITTED,
            resume_path="/data/resumes/test_resume.pdf",
        )
        db.add(app_obj)
        db.commit()
        app_id = app_obj.id
        db.close()

        import tempfile

        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            f.write(b"%PDF-1.4 fake content")
            temp_path = f.name

        try:
            db = create_session()
            app_update = db.query(Application).filter(Application.id == app_id).first()
            app_update.resume_path = temp_path
            db.commit()
            db.close()

            r = client.get(
                f"/applications/{app_id}/download/resume",
                headers=_auth(token),
            )
            assert r.status_code == 200
        finally:
            os.unlink(temp_path)

    def test_download_cover_letter(self):
        client, token, user_id, job_id = _setup()

        import tempfile

        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False, mode="w") as f:
            f.write("Dear Hiring Manager,\n\nI am writing to apply...")
            temp_path = f.name

        try:
            db = create_session()
            app_obj = Application(
                user_id=user_id,
                job_id=job_id,
                status=ApplicationStatus.SUBMITTED,
                cover_letter_path=temp_path,
            )
            db.add(app_obj)
            db.commit()
            app_id = app_obj.id
            db.close()

            r = client.get(
                f"/applications/{app_id}/download/cover_letter",
                headers=_auth(token),
            )
            assert r.status_code == 200
        finally:
            os.unlink(temp_path)

    def test_download_nonexistent_doc_returns_404(self):
        client, token, user_id, job_id = _setup()

        db = create_session()
        app_obj = Application(
            user_id=user_id,
            job_id=job_id,
            status=ApplicationStatus.DISCOVERED,
        )
        db.add(app_obj)
        db.commit()
        app_id = app_obj.id
        db.close()

        r = client.get(
            f"/applications/{app_id}/download/resume",
            headers=_auth(token),
        )
        assert r.status_code in (404, 400)


class TestApplicationDocuments:
    def test_add_document(self):
        client, token, user_id, job_id = _setup()

        r = client.post(
            "/applications",
            json={"job_id": job_id, "notes": ""},
            headers=_auth(token),
        )
        app_id = r.json()["id"]

        r = client.post(
            f"/applications/{app_id}/documents?doc_type=resume&file_path=users/{user_id}/test.pdf&quality_score=85&truth_level=GENERATED",
            headers=_auth(token),
        )
        assert r.status_code == 201
        data = r.json()
        assert data["doc_type"] == "resume"
        assert data["file_path"] == f"users/{user_id}/test.pdf"

    def test_list_documents(self):
        client, token, user_id, job_id = _setup()

        r = client.post(
            "/applications",
            json={"job_id": job_id, "notes": ""},
            headers=_auth(token),
        )
        app_id = r.json()["id"]

        client.post(
            f"/applications/{app_id}/documents?doc_type=resume&file_path=users/{user_id}/r.pdf",
            headers=_auth(token),
        )
        client.post(
            f"/applications/{app_id}/documents?doc_type=cover_letter&file_path=users/{user_id}/cl.txt",
            headers=_auth(token),
        )

        r = client.get(f"/applications/{app_id}/documents", headers=_auth(token))
        assert r.status_code == 200
        docs = r.json()
        assert len(docs) == 2
