"""Repository pattern for database access.

Replaces legacy tracker/database.py raw SQL with SQLAlchemy model operations.
"""
from .job_repo import JobRepository
from .application_repo import ApplicationRepository

__all__ = ["JobRepository", "ApplicationRepository"]
