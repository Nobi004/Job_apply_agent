"""Outbox wiring RED: domain transitions persist idempotent events."""

from src.auth import hash_password
from src.db import create_session, get_engine
from src.models.admin_tail import OutboxEvent
from src.models.application import Application, ApplicationStatus
from src.models.base import Base
from src.models.job import Job
from src.models.user import User


def _db():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return create_session()


def test_submit_writes_stable_outbox_event():
    from src.application.service import ApplicationService

    db = _db()
    try:
        u = User(email="o@example.com", username="outboxuser", hashed_password=hash_password("Password1234!x"))
        db.add(u)
        db.flush()
        db.add(Job(id=1, title="T", company_name="C", url="http://o/1", source="t"))
        db.commit()
        svc = ApplicationService(db, user_id=u.id)
        app = svc.create_application(job_id=1)
        assert db.query(OutboxEvent).filter(OutboxEvent.event_id == f"app:{app.id}:created").count() == 1
        # Walk the state machine to an approvable state, then exercise service paths.
        from src.models.application import ApplicationStatus
        from src.repositories.application_repo import ApplicationRepository

        repo = ApplicationRepository(db)
        repo.transition(app.id, ApplicationStatus.PREPARED, trigger="test")
        repo.transition(app.id, ApplicationStatus.WAITING_FOR_REVIEW, trigger="test")
        db.commit()
        svc.approve(app.id)
        svc.submit(app.id)
        assert db.query(OutboxEvent).filter(OutboxEvent.event_id == f"app:{app.id}:submitted").count() == 1
    finally:
        db.close()


def test_outbox_republish_deduplicates():
    from src.admin.outbox import publish

    db = _db()
    try:
        first = publish(db, "evt-dup", "resume.completed", {"ok": True})
        second = publish(db, "evt-dup", "resume.completed", {"ok": True})
        assert first is True  # created
        assert second is False  # duplicate
        assert db.query(OutboxEvent).filter(OutboxEvent.event_id == "evt-dup").count() == 1
    finally:
        db.close()
