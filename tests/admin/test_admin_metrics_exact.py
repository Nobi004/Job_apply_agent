"""Repair 3 RED: metrics match deterministic fixtures exactly."""
from datetime import datetime, timedelta, timezone

from src.admin.metrics import compute
from src.auth import hash_password
from src.db import create_session, get_engine
from src.models.application import Application, ApplicationStatus
from src.models.base import Base
from src.models.candidate import CandidateProfile
from src.models.job import Job
from src.models.search_run import SearchRun
from src.models.user import User
from src.models.user_job_state import UserJobState


def _db():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return create_session()


def _user(db, email, days_ago=10, verified=True):
    now = datetime.now(timezone.utc)
    u = User(
        email=email,
        username=email.split("@")[0],
        hashed_password=hash_password("Password1234!x"),
        email_verified_at=now - timedelta(days=days_ago - 1) if verified else None,
        created_at=now - timedelta(days=days_ago),
    )
    db.add(u)
    db.commit()
    return u


def test_activation_counts_only_true_activation():
    db = _db()
    try:
        now = datetime.now(timezone.utc)
        active = _user(db, "act@example.com", days_ago=10)
        # Profile completed within 7d of signup (v3 checks profile timing).
        db.add(
            CandidateProfile(
                user_id=active.id,
                name="A",
                email="act@example.com",
                created_at=now - timedelta(days=8),
            )
        )
        db.add(Job(title="T", company_name="C", url="http://a/1", source="t"))
        db.commit()
        job = db.query(Job).first()
        # Saved within 7 days of signup (save-action time = updated_at).
        db.add(
            UserJobState(
                user_id=active.id,
                job_id=job.id,
                saved=True,
                created_at=now - timedelta(days=8),
                updated_at=now - timedelta(days=8),
            )
        )
        # Inactive user: verified but never saved.
        _user(db, "idle@example.com", days_ago=10)
        db.commit()
        result = compute(db, "activation")
        assert result["denominator"] == 2, result
        assert result["numerator"] == 1, result
    finally:
        db.close()


def test_wau_counts_distinct_users_not_rows():
    db = _db()
    try:
        u = _user(db, "w@example.com", days_ago=30)
        db.add(Job(title="T", company_name="C", url="http://w/1", source="t"))
        db.commit()
        job = db.query(Job).first()
        for _ in range(5):
            db.add(Application(job_id=job.id, user_id=u.id, status=ApplicationStatus.PREPARED))
        db.commit()
        result = compute(db, "wau")
        assert result["numerator"] == 1, result
    finally:
        db.close()


def test_empty_rate_ignores_failed_runs_and_empty_window_unavailable():
    db = _db()
    try:
        assert compute(db, "empty_search_rate")["status"] == "unavailable"
        u = _user(db, "e@example.com", days_ago=30)
        db.add(SearchRun(user_id=u.id, status="completed", jobs_matched=0))
        db.add(SearchRun(user_id=u.id, status="failed", jobs_matched=0))
        db.add(SearchRun(user_id=u.id, status="completed", jobs_matched=3))
        db.commit()
        result = compute(db, "empty_search_rate")
        assert (result["numerator"], result["denominator"]) == (1, 2), result
    finally:
        db.close()


def test_interview_conversion_handles_naive_datetimes():
    db = _db()
    try:
        u = _user(db, "i@example.com", days_ago=60)
        db.add(Job(title="T", company_name="C", url="http://i/1", source="t"))
        db.add(Job(title="T", company_name="C", url="http://i/2", source="t"))
        db.commit()
        jobs = db.query(Job).all()
        old_naive = datetime.now() - timedelta(days=40)  # naive on purpose
        db.add(Application(job_id=jobs[0].id, user_id=u.id, status=ApplicationStatus.INTERVIEW, created_at=old_naive, applied_at=old_naive))
        db.add(Application(job_id=jobs[1].id, user_id=u.id, status=ApplicationStatus.REJECTED, created_at=old_naive, applied_at=old_naive))
        db.commit()
        result = compute(db, "interview_conversion_30d")
        assert (result["numerator"], result["denominator"]) == (1, 2), result
    finally:
        db.close()
