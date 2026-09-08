"""Repository pattern for database access.

Replaces legacy tracker/database.py raw SQL with SQLAlchemy model operations.
"""

from .application_repo import ApplicationRepository
from .job_repo import JobRepository

__all__ = ["JobRepository", "ApplicationRepository"]
