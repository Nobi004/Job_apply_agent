import os
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.exc import IntegrityError

from src.models.base import Base
from src.models.user import User
from src.models.job import Job
from src.models.user_job_state import UserJobState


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


def test_unique_user_job_enforced(db_session):
    sess = db_session  # fixture: sqlite memory, already migrated via Base.metadata.create_all
    u = User(email="u1@test.com", username="u1", hashed_password="x")
    sess.add(u)
    sess.flush()
    j = Job(title="AI Engineer", company_name="Acme", url="https://example.com/j/1", source="test")
    sess.add(j)
    sess.flush()
    s1 = UserJobState(user_id=u.id, job_id=j.id)
    sess.add(s1)
    sess.commit()
    s2 = UserJobState(user_id=u.id, job_id=j.id)
    sess.add(s2)
    with pytest.raises(IntegrityError):
        sess.commit()
    sess.rollback()
