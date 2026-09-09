"""Job URL idempotent save test (Task 6)."""
import os
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.models.base import Base
from src.models.job import Job
from src.repositories.job_repo import JobRepository


@pytest.fixture
def db_session():
    """Isolated in-memory sqlite session with all tables (simulates alembic upgrade head)."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_con, _rec):
        cur = dbapi_con.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    sess = Session()
    yield sess
    sess.rollback()
    sess.close()
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_job_url_idempotent(db_session):
    repo = JobRepository(db_session)
    url = "https://example.com/j/verify-1"
    id1 = repo.save({"title": "AI Engineer", "company_name": "Acme", "url": url, "source": "test", "description": "x"})
    id2 = repo.save({"title": "AI Engineer", "company_name": "Acme", "url": url, "source": "test", "description": "x"})
    assert id2 == id1
    assert db_session.query(Job).filter_by(url=url).count() == 1
