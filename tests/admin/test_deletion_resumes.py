"""Wave 4 RED: deletion removes resume rows/files without breaking links/audit/usage."""
from src.auth import hash_password
from src.db import create_session, get_engine
from src.models.admin_ops import UsageOperation
from src.models.application import Application, ApplicationDocument, ApplicationStatus
from src.models.base import Base
from src.models.job import Job
from src.models.resume import Resume
from src.models.user import AuditLog, User
from src.privacy.deletion import execute_deletion


def _setup(tmp_path):
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = create_session()
    u = User(email="rdel@example.com", username="rdeluser", hashed_password=hash_password("test123"))
    db.add(u)
    db.flush()
    uid = u.id
    f = tmp_path / "resume.pdf"
    f.write_bytes(b"%PDF-fake")
    f_doc = tmp_path / "generated.pdf"
    f_doc.write_bytes(b"%PDF-generated")
    db.add(
        Resume(
            user_id=uid,
            label="Primary",
            role_tag="backend",
            original_filename="resume.pdf",
            mime="application/pdf",
            storage_path=str(f),
            sha256="abc",
        )
    )
    db.add(Job(title="T", company_name="C", url="https://example.com/rd1", source="t"))
    db.flush()
    resume = db.query(Resume).filter(Resume.user_id == uid).first()
    job = db.query(Job).filter(Job.url == "https://example.com/rd1").first()
    db.add(Application(job_id=job.id, user_id=uid, status=ApplicationStatus.PREPARED, source_resume_id=resume.id))
    db.flush()
    app_row = db.query(Application).filter(Application.user_id == uid).first()
    db.add(
        ApplicationDocument(
            application_id=app_row.id, doc_type="resume", file_path=str(f_doc), source_resume_id=resume.id
        )
    )
    db.add(
        UsageOperation(user_id=uid, meter="resume.generated", operation_key="rd-op-1", status="consumed", units=1)
    )
    db.add(AuditLog(user_id=uid, action="test.action", resource="test", details="{}"))
    db.commit()
    db.close()
    return uid, str(f)


def test_deletion_clears_resume_graph_and_files(tmp_path):
    import os

    uid, fpath = _setup(tmp_path)
    db = create_session()
    try:
        result = execute_deletion(db, uid)
        assert result["status"] == "completed", result
        assert db.query(Resume).filter(Resume.user_id == uid).first() is None
        assert db.query(Application).filter(Application.user_id == uid).first() is None
        assert db.query(ApplicationDocument).count() == 0
        assert db.query(UsageOperation).filter(UsageOperation.user_id == uid).first() is None
        assert not os.path.exists(fpath), "resume bytes left on disk"
        # Audit integrity retained with nulled subject (not deleted).
        assert db.query(AuditLog).filter(AuditLog.action == "test.action").first() is not None
    finally:
        db.close()
