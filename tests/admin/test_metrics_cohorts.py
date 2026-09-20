"""C1 RED: exact cohort/event bounds (R07 acceptance cases)."""
from datetime import datetime, timedelta, timezone

from src.admin.metrics import compute
from src.auth import hash_password
from src.db import create_session, get_engine
from src.models.application import Application, ApplicationStatus
from src.models.base import Base
from src.models.job import Job
from src.models.user import User


def _db():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return create_session()


def test_late_verification_excluded_from_activation():
    db = _db()
    try:
        now = datetime.now(timezone.utc)
        # Signed up 10d ago, verified 7.5d after signup (late) + profile + save.
        u = User(
            email="late@example.com",
            username="late",
            hashed_password=hash_password("x"),
            email_verified_at=now - timedelta(days=2, hours=12),
            created_at=now - timedelta(days=10),
        )
        db.add(u)
        db.commit()
        from src.models.candidate import CandidateProfile

        db.add(CandidateProfile(user_id=u.id, name="L", email="late@example.com"))
        db.add(Job(title="T", company_name="C", url="http://late/1", source="t"))
        db.commit()
        job = db.query(Job).filter(Job.url == "http://late/1").first()
        from src.models.user_job_state import UserJobState

        db.add(UserJobState(user_id=u.id, job_id=job.id, saved=True))
        db.commit()
        result = compute(db, "activation")
        assert result["numerator"] == 0, result
    finally:
        db.close()


def test_today_submission_not_mature():
    db = _db()
    try:
        now = datetime.now(timezone.utc)
        u = User(email="m@example.com", username="m", hashed_password=hash_password("x"))
        db.add(u)
        db.commit()
        db.add(Job(title="T", company_name="C", url="http://m/1", source="t"))
        db.add(Job(title="T", company_name="C", url="http://m/2", source="t"))
        db.commit()
        jobs = db.query(Job).all()
        # Created 60d ago but submitted TODAY -> not mature.
        db.add(
            Application(
                job_id=jobs[0].id,
                user_id=u.id,
                status=ApplicationStatus.SUBMITTED,
                created_at=now - timedelta(days=60),
                applied_at=now,
            )
        )
        # Submitted 40d ago -> mature denominator.
        db.add(
            Application(
                job_id=jobs[1].id,
                user_id=u.id,
                status=ApplicationStatus.SUBMITTED,
                created_at=now - timedelta(days=40),
                applied_at=now - timedelta(days=40),
            )
        )
        db.commit()
        result = compute(db, "interview_conversion_30d")
        assert result["denominator"] == 1, result
    finally:
        db.close()


def test_north_star_counts_month_interview_on_older_app():
    db = _db()
    try:
        now = datetime.now(timezone.utc)
        u = User(email="n@example.com", username="n", hashed_password=hash_password("x"))
        db.add(u)
        db.commit()
        db.add(Job(title="T", company_name="C", url="http://n/1", source="t"))
        db.commit()
        job = db.query(Job).first()
        db.add(
            Application(
                job_id=job.id,
                user_id=u.id,
                status=ApplicationStatus.INTERVIEW,
                created_at=now - timedelta(days=60),
                applied_at=now - timedelta(days=60),
                interview_at=now - timedelta(days=2),
            )
        )
        # Seeker activity this month so the cohort is non-empty.
        from src.models.user_job_state import UserJobState

        db.add(UserJobState(user_id=u.id, job_id=job.id, saved=True))
        db.commit()
        result = compute(db, "north_star")
        assert result["numerator"] == 1, result
    finally:
        db.close()
