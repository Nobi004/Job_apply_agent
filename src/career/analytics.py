"""Career Analytics — conversion rates, response rates, trends.

Analyzes application outcomes across the full lifecycle to provide
actionable intelligence on what's working and what isn't.
"""

import logging
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Dict, List

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models.application import Application, ApplicationStatus

logger = logging.getLogger(__name__)


class CareerAnalytics:
    """Analytics engine for career outcomes."""

    def __init__(self, session: Session, user_id=None):
        self.session = session
        self.user_id = user_id

    def _scope(self, query):
        if self.user_id is not None:
            return query.filter(Application.user_id == self.user_id)
        return query

    def get_overview(self, days: int = 90) -> Dict:
        """
        Get high-level career analytics for the last N days.

        Returns conversion rates, response times, and trend data.
        """
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        q = self.session.query(Application).filter(Application.created_at >= cutoff)
        q = self._scope(q)
        apps = q.all()

        if not apps:
            return self._empty_overview()

        total = len(apps)
        applied = [
            a
            for a in apps
            if a.status.value not in ("discovered", "qualified", "shortlisted", "prepared", "ready_to_apply")
        ]
        responded = [a for a in apps if a.response_at is not None]
        interviewed = [
            a
            for a in apps
            if a.status in (ApplicationStatus.INTERVIEW, ApplicationStatus.TECHNICAL, ApplicationStatus.FINAL)
        ]
        offers = [a for a in apps if a.status in (ApplicationStatus.OFFER, ApplicationStatus.ACCEPTED)]
        rejected = [a for a in apps if a.status == ApplicationStatus.REJECTED]

        # Response time (days between applied and response)
        response_times = []
        for a in responded:
            if a.applied_at and a.response_at:
                delta = (a.response_at - a.applied_at).days
                response_times.append(delta)

        # Interview time (days between applied and interview)
        interview_times = []
        for a in interviewed:
            if a.applied_at and a.interview_at:
                delta = (a.interview_at - a.applied_at).days
                interview_times.append(delta)

        return {
            "period_days": days,
            "total_applications": total,
            "applied": len(applied),
            "responded": len(responded),
            "interviews": len(interviewed),
            "offers": len(offers),
            "rejected": len(rejected),
            "response_rate": round(len(responded) / max(len(applied), 1) * 100, 1),
            "interview_rate": round(len(interviewed) / max(len(applied), 1) * 100, 1),
            "offer_rate": round(len(offers) / max(len(applied), 1) * 100, 1),
            "avg_response_days": round(sum(response_times) / max(len(response_times), 1), 1),
            "avg_interview_days": round(sum(interview_times) / max(len(interview_times), 1), 1),
        }

    def get_by_source(self, days: int = 90) -> List[Dict]:
        """Get analytics broken down by job source."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)

        _results = (
            self.session.query(
                Application.status,
                func.count(Application.id),
            )
            .join(Application.job)
            .filter(Application.created_at >= cutoff)
            .group_by(Application.status)
            .all()
        )

        # Group by source via job
        source_stats: defaultdict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "interviews": 0, "offers": 0})
        apps = self._scope(self.session.query(Application).filter(Application.created_at >= cutoff)).all()
        for app in apps:
            if app.job:
                source = app.job.source or "unknown"
                source_stats[source]["total"] += 1
                if app.status in (ApplicationStatus.INTERVIEW, ApplicationStatus.TECHNICAL, ApplicationStatus.FINAL):
                    source_stats[source]["interviews"] += 1
                if app.status in (ApplicationStatus.OFFER, ApplicationStatus.ACCEPTED):
                    source_stats[source]["offers"] += 1

        return [
            {
                "source": source,
                "total": stats["total"],
                "interviews": stats["interviews"],
                "offers": stats["offers"],
                "interview_rate": round(stats["interviews"] / max(stats["total"], 1) * 100, 1),
            }
            for source, stats in sorted(source_stats.items(), key=lambda x: x[1]["total"], reverse=True)
        ]

    def get_by_company_size(self, days: int = 90) -> List[Dict]:
        """Get analytics by company (placeholder — needs company_size field)."""
        # Simplified: just group by company name
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        apps = self._scope(self.session.query(Application).filter(Application.created_at >= cutoff)).all()

        company_stats: defaultdict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "interviews": 0})
        for app in apps:
            if app.job:
                company = app.job.company_name or "unknown"
                company_stats[company]["total"] += 1
                if app.status in (ApplicationStatus.INTERVIEW, ApplicationStatus.TECHNICAL, ApplicationStatus.FINAL):
                    company_stats[company]["interviews"] += 1

        return [
            {
                "company": company,
                "total": stats["total"],
                "interviews": stats["interviews"],
                "interview_rate": round(stats["interviews"] / max(stats["total"], 1) * 100, 1),
            }
            for company, stats in sorted(company_stats.items(), key=lambda x: x[1]["total"], reverse=True)
        ]

    def get_time_trends(self, days: int = 90) -> List[Dict]:
        """Get weekly application and interview trends."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        apps = (
            self._scope(self.session.query(Application).filter(Application.created_at >= cutoff))
            .order_by(Application.created_at)
            .all()
        )

        # Group by week
        weekly: defaultdict[str, dict[str, int]] = defaultdict(lambda: {"applied": 0, "interviews": 0, "offers": 0})
        for app in apps:
            week = app.created_at.strftime("%Y-W%W")
            weekly[week]["applied"] += 1
            if app.status in (ApplicationStatus.INTERVIEW, ApplicationStatus.TECHNICAL, ApplicationStatus.FINAL):
                weekly[week]["interviews"] += 1
            if app.status in (ApplicationStatus.OFFER, ApplicationStatus.ACCEPTED):
                weekly[week]["offers"] += 1

        return [{"week": week, **stats} for week, stats in sorted(weekly.items())]

    def get_application_quality_correlation(self, days: int = 90) -> Dict:
        """Check if higher quality scores correlate with interviews."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        apps = (
            self._scope(
                self.session.query(Application).filter(
                    Application.created_at >= cutoff,
                    Application.quality_score.isnot(None),
                )
            ).all()
        )

        if not apps:
            return {"correlation": "insufficient_data"}

        scored = []
        for app in apps:
            is_interview = app.status in (
                ApplicationStatus.INTERVIEW,
                ApplicationStatus.TECHNICAL,
                ApplicationStatus.FINAL,
            )
            scored.append((app.quality_score, is_interview))

        # Simple correlation: avg score of interviewed vs not
        interviewed_scores = [s for s, i in scored if i]
        not_interviewed_scores = [s for s, i in scored if not i]

        avg_interviewed = sum(interviewed_scores) / len(interviewed_scores) if interviewed_scores else 0
        avg_not_interviewed = sum(not_interviewed_scores) / len(not_interviewed_scores) if not_interviewed_scores else 0

        return {
            "total_scored": len(scored),
            "avg_score_interviewed": round(avg_interviewed, 1),
            "avg_score_not_interviewed": round(avg_not_interviewed, 1),
            "score_advantage": round(avg_interviewed - avg_not_interviewed, 1),
        }

    def _empty_overview(self) -> Dict:
        return {
            "period_days": 90,
            "total_applications": 0,
            "applied": 0,
            "responded": 0,
            "interviews": 0,
            "offers": 0,
            "rejected": 0,
            "response_rate": 0,
            "interview_rate": 0,
            "offer_rate": 0,
            "avg_response_days": 0,
            "avg_interview_days": 0,
        }
