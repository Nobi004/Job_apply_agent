"""A5 RED: deletion removes private jobs + owned rows, redacts cases, expires subject exports."""
from src.auth import hash_password
from src.db import create_session, get_engine
from src.models.admin_cases import ExportJob, SupportCase
from src.models.base import Base
from src.models.job import Job
from src.models.user import User
from src.models.user_job_state import UserJobState
from src.privacy.deletion import execute_deletion


def _setup():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = create_session()
    u = User(email="del@example.com", username="deluser", hashed_password=hash_password("test123"))
    db.add(u)
    db.flush()
    uid = u.id
    # private job owned by user + one global job that must survive
    db.add(Job(title="Private", company_name="P", url="https://example.com/priv1", source="t", user_id=uid, description="personal notes"))
    db.add(Job(title="Global", company_name="G", url="https://example.com/glob1", source="t", user_id=None))
    db.add(UserJobState(user_id=uid, job_id=1, saved=True))
    db.add(SupportCase(user_id=uid, category="general", summary="free-text personal notes here"))
    db.add(ExportJob(report="users", format="csv", status="completed", row_count=1, checksum="x", content=f"{uid},deluser,del@example.com,1"))
    db.add(ExportJob(report="users", format="csv", status="completed", row_count=1, checksum="y", content="999,other,other@example.com,1"))
    db.commit()
    db.close()
    return uid


def test_private_job_removed_global_kept():
    uid = _setup()
    db = create_session()
    try:
        result = execute_deletion(db, uid)
        assert result["status"] == "completed", result
        assert db.query(Job).filter(Job.url == "https://example.com/priv1").first() is None
        assert db.query(Job).filter(Job.url == "https://example.com/glob1").first() is not None
        assert db.query(UserJobState).filter(UserJobState.user_id == uid).first() is None
    finally:
        db.close()


def test_case_redacted_and_unrelated_export_kept():
    uid = _setup()
    db = create_session()
    try:
        execute_deletion(db, uid)
        cases = db.query(SupportCase).filter(SupportCase.user_id == uid).all()
        for c in cases:
            assert "personal notes" not in (c.summary or ""), c.summary
        other = db.query(ExportJob).filter(ExportJob.checksum == "y").first()
        assert other is not None and other.status == "completed" and other.content != ""
        own = db.query(ExportJob).filter(ExportJob.checksum == "x").first()
        assert own is not None and own.status == "expired" and own.content == ""
    finally:
        db.close()
