"""F05: deletion removes bytes, achievements, exports; honest partial status."""

import os

from fastapi.testclient import TestClient

from src.api.main import app
from src.auth import hash_password
from src.db import create_session, get_engine
from src.models.admin_cases import ExportJob
from src.models.application import Application, ApplicationDocument, ApplicationStatus
from src.models.base import Base
from src.models.candidate import CandidateExperience, CandidateProfile, ExperienceAchievement
from src.models.job import Job
from src.models.user import User

from .helpers import provision_owner


def _client():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return TestClient(app)


def _seed(tmp_path):
    db = create_session()
    try:
        u = User(email="gone@example.com", username="goneuser", hashed_password=hash_password("Password1234!x"))
        db.add(u)
        db.flush()
        p = CandidateProfile(user_id=u.id, name="Gone", email="gone@example.com")
        db.add(p)
        db.flush()
        e = CandidateExperience(candidate_id=p.id, company="Acme", role="Eng")
        db.add(e)
        db.flush()
        db.add(ExperienceAchievement(experience_id=e.id, description="did things"))
        doc_file = tmp_path / "resume.pdf"
        doc_file.write_bytes(b"%PDF-fake")
        db.add(Job(title="T", company_name="C", url="http://x/y", source="test"))
        db.flush()
        job = db.query(Job).filter(Job.url == "http://x/y").first()
        app_row = Application(job_id=job.id, user_id=u.id, status=ApplicationStatus.PREPARED, resume_path=str(doc_file))
        db.add(app_row)
        db.flush()
        db.add(ApplicationDocument(application_id=app_row.id, doc_type="resume", file_path=str(doc_file)))
        db.add(
            ExportJob(
                report="users",
                format="csv",
                status="completed",
                row_count=1,
                content="gone@example.com",
                requester_id=None,
            )
        )
        db.commit()
        return u.id, str(doc_file)
    finally:
        db.close()


def _staff(c):
    provision_owner()
    r = c.post("/api/admin/v1/auth/login", json={"email": "owner@example.com", "password": "OwnerPass1234!x"})
    t = r.json()["access_token"]
    c.post(
        "/api/admin/v1/auth/step-up",
        json={"password": "OwnerPass1234!x"},
        headers={"Authorization": f"Bearer {t}"},
    )
    return t


def test_deletion_removes_bytes_achievements_exports(tmp_path):
    c = _client()
    uid, doc_file = _seed(tmp_path)
    t = _staff(c)
    r = c.post(
        "/api/admin/v1/data-requests",
        json={"user_id": uid, "type": "deletion"},
        headers={"Authorization": f"Bearer {t}"},
    )
    assert r.status_code in (200, 202), r.text
    assert r.json()["status"] == "completed"
    assert not os.path.exists(doc_file), "document bytes must be removed"
    db = create_session()
    try:
        assert db.query(ExperienceAchievement).count() == 0
        assert db.query(CandidateProfile).filter(CandidateProfile.user_id == uid).first() is None
        assert db.query(Application).filter(Application.user_id == uid).first() is None
        jobs = db.query(ExportJob).all()
        assert all("gone@example.com" not in (j.content or "") for j in jobs)
        assert db.query(User).filter(User.id == uid).first() is None
    finally:
        db.close()


def test_restore_replay_removes_full_graph(tmp_path):
    c = _client()
    uid, _ = _seed(tmp_path)
    t = _staff(c)
    h = {"Authorization": f"Bearer {t}"}
    c.post("/api/admin/v1/data-requests", json={"user_id": uid, "type": "deletion"}, headers=h)
    # Simulate backup restore resurrecting identity + candidate rows.
    # Parent rows flush first (same ordering production registration uses).
    db = create_session()
    try:
        db.add(User(id=uid, email="gone@example.com", username="goneuser", hashed_password="x"))
        db.flush()
        db.add(CandidateProfile(user_id=uid, name="Gone", email="gone@example.com"))
        db.commit()
    finally:
        db.close()
    r = c.post("/api/admin/v1/privacy/replay", headers=h)
    assert r.status_code == 200
    assert r.json()["removed"] >= 1
    db = create_session()
    try:
        assert db.query(User).filter(User.id == uid).first() is None
        assert db.query(CandidateProfile).filter(CandidateProfile.user_id == uid).first() is None
    finally:
        db.close()
