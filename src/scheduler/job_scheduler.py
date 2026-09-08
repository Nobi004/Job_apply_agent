"""APScheduler-based job scheduler for CareerOS."""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, List

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

logger = logging.getLogger(__name__)


class JobScheduler:
    """Manage scheduled background jobs."""

    def __init__(self):
        self._scheduler = BackgroundScheduler()
        self._jobs: Dict[str, Dict[str, Any]] = {}

    def add_interval_job(
        self,
        func: Callable,
        job_id: str,
        seconds: int = 3600,
        **kwargs,
    ):
        """Add a job that runs at a fixed interval.

        Args:
            func: Function to call.
            job_id: Unique job identifier.
            seconds: Interval in seconds.
        """
        self._scheduler.add_job(
            func,
            trigger=IntervalTrigger(seconds=seconds),
            id=job_id,
            replace_existing=True,
            **kwargs,
        )
        self._jobs[job_id] = {"type": "interval", "seconds": seconds, "func": func.__name__}
        logger.info("Scheduled interval job: %s (every %ds)", job_id, seconds)

    def add_cron_job(
        self,
        func: Callable,
        job_id: str,
        hour: int = 8,
        minute: int = 0,
        **kwargs,
    ):
        """Add a job that runs daily at a specific time.

        Args:
            func: Function to call.
            job_id: Unique job identifier.
            hour: Hour of day (0-23).
            minute: Minute of hour (0-59).
        """
        self._scheduler.add_job(
            func,
            trigger=CronTrigger(hour=hour, minute=minute),
            id=job_id,
            replace_existing=True,
            **kwargs,
        )
        self._jobs[job_id] = {"type": "cron", "hour": hour, "minute": minute, "func": func.__name__}
        logger.info("Scheduled cron job: %s (daily at %02d:%02d)", job_id, hour, minute)

    def add_weekly_job(
        self,
        func: Callable,
        job_id: str,
        day_of_week: str = "mon",
        hour: int = 8,
        minute: int = 0,
    ):
        """Add a job that runs weekly."""
        self._scheduler.add_job(
            func,
            trigger=CronTrigger(day_of_week=day_of_week, hour=hour, minute=minute),
            id=job_id,
            replace_existing=True,
        )
        self._jobs[job_id] = {"type": "weekly", "day": day_of_week, "hour": hour, "func": func.__name__}
        logger.info("Scheduled weekly job: %s (%s at %02d:%02d)", job_id, day_of_week, hour, minute)

    def remove_job(self, job_id: str):
        """Remove a scheduled job."""
        try:
            self._scheduler.remove_job(job_id)
            self._jobs.pop(job_id, None)
            logger.info("Removed job: %s", job_id)
        except Exception:
            pass

    def start(self):
        """Start the scheduler."""
        if not self._scheduler.running:
            self._scheduler.start()
            logger.info("Scheduler started with %d jobs", len(self._jobs))

    def stop(self):
        """Stop the scheduler."""
        if self._scheduler.running:
            self._scheduler.shutdown(wait=False)
            logger.info("Scheduler stopped")

    def get_jobs(self) -> List[Dict[str, Any]]:
        """List all scheduled jobs."""
        jobs = []
        for job in self._scheduler.get_jobs():
            next_run = None
            try:
                if hasattr(job, "next_run_time") and job.next_run_time:
                    next_run = str(job.next_run_time)
            except Exception:
                pass
            jobs.append(
                {
                    "id": job.id,
                    "next_run": next_run,
                    "trigger": str(job.trigger),
                }
            )
        return jobs

    def get_status(self) -> Dict[str, Any]:
        """Get scheduler status."""
        return {
            "running": self._scheduler.running,
            "job_count": len(self._scheduler.get_jobs()),
            "jobs": self._jobs,
        }

    def run_job_now(self, job_id: str):
        """Trigger a job immediately."""
        job = self._scheduler.get_job(job_id)
        if job:
            job.func()
            logger.info("Manually triggered job: %s", job_id)
