"""Cron Scheduler — Time-based job scheduling.

Manages recurring and one-shot scheduled tasks with retry logic.
Uses APScheduler when available, falls back to a simple timer.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class ScheduledJob:
    job_id: str
    name: str
    handler_name: str = ""
    schedule: str = ""  # cron expression or interval
    interval_seconds: float = 0.0
    args: tuple = ()
    kwargs: Dict[str, Any] = field(default_factory=dict)
    enabled: bool = True
    last_run: float = 0.0
    next_run: float = 0.0
    run_count: int = 0
    last_error: str = ""
    status: str = "pending"  # pending, running, completed, failed

    def to_dict(self) -> dict:
        return {
            "job_id": self.job_id,
            "name": self.name,
            "handler_name": self.handler_name,
            "schedule": self.schedule,
            "interval_seconds": self.interval_seconds,
            "enabled": self.enabled,
            "last_run": self.last_run,
            "next_run": self.next_run,
            "run_count": self.run_count,
            "last_error": self.last_error,
            "status": self.status,
        }


class CronScheduler:
    """Simple cron-like scheduler with APScheduler integration."""

    def __init__(self):
        self._handlers: Dict[str, Callable] = {}
        self._jobs: Dict[str, ScheduledJob] = {}
        self._running = False

    def register_handler(self, name: str, handler: Callable) -> None:
        """Register a named handler for scheduled jobs."""
        self._handlers[name] = handler

    def add_job(
        self,
        job_id: str,
        name: str,
        handler_name: str,
        interval_seconds: float = 3600.0,
        schedule: str = "",
        args: tuple = (),
        kwargs: Optional[Dict[str, Any]] = None,
    ) -> ScheduledJob:
        """Add a scheduled job."""
        now = time.time()
        job = ScheduledJob(
            job_id=job_id,
            name=name,
            handler_name=handler_name,
            schedule=schedule,
            interval_seconds=interval_seconds,
            args=args,
            kwargs=kwargs or {},
            next_run=now + interval_seconds,
        )
        self._jobs[job_id] = job
        return job

    def remove_job(self, job_id: str) -> bool:
        """Remove a scheduled job."""
        return self._jobs.pop(job_id, None) is not None

    def get_job(self, job_id: str) -> Optional[ScheduledJob]:
        """Get a job by ID."""
        return self._jobs.get(job_id)

    def list_jobs(self, enabled_only: bool = False) -> List[ScheduledJob]:
        """List all scheduled jobs."""
        jobs = list(self._jobs.values())
        if enabled_only:
            jobs = [j for j in jobs if j.enabled]
        return jobs

    def enable_job(self, job_id: str) -> bool:
        """Enable a job."""
        job = self._jobs.get(job_id)
        if job:
            job.enabled = True
            return True
        return False

    def disable_job(self, job_id: str) -> bool:
        """Disable a job."""
        job = self._jobs.get(job_id)
        if job:
            job.enabled = False
            return True
        return False

    def run_job(self, job_id: str) -> bool:
        """Manually trigger a job execution."""
        job = self._jobs.get(job_id)
        if not job:
            return False

        handler = self._handlers.get(job.handler_name)
        if not handler:
            job.last_error = f"Handler not found: {job.handler_name}"
            job.status = "failed"
            return False

        job.status = "running"
        job.last_run = time.time()

        try:
            handler(*job.args, **job.kwargs)
            job.status = "completed"
            job.run_count += 1
            job.last_error = ""
            job.next_run = time.time() + job.interval_seconds
            return True
        except Exception as e:
            job.status = "failed"
            job.last_error = str(e)
            logger.error("Job %s failed: %s", job_id, e)
            return False

    def tick(self) -> int:
        """Check for due jobs and execute them.

        Returns:
            Number of jobs executed.
        """
        now = time.time()
        executed = 0

        for job in self._jobs.values():
            if not job.enabled:
                continue
            if job.next_run > now:
                continue
            if job.status == "running":
                continue

            if self.run_job(job.job_id):
                executed += 1

        return executed

    def get_stats(self) -> Dict[str, Any]:
        """Get scheduler statistics."""
        jobs = list(self._jobs.values())
        return {
            "total_jobs": len(jobs),
            "enabled_jobs": sum(1 for j in jobs if j.enabled),
            "running_jobs": sum(1 for j in jobs if j.status == "running"),
            "failed_jobs": sum(1 for j in jobs if j.status == "failed"),
            "total_runs": sum(j.run_count for j in jobs),
        }
