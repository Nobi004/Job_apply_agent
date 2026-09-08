"""Policy enforcement engine.

Loads the user's active AgentPolicy and validates actions against it
before allowing application creation, submission, or auto-apply.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from ..models.policy import AgentPolicy
from ..models.user import Subscription

logger = logging.getLogger(__name__)


@dataclass
class PolicyCheckResult:
    """Result of a policy check."""

    allowed: bool
    reason: str = ""
    blocked_by: str = ""  # Which policy rule blocked


@dataclass
class PolicyGuard:
    """Enforces AgentPolicy rules before application actions.

    Usage:
        guard = PolicyGuard(db, user_id=1, candidate_id=1)
        result = guard.check_can_apply(job_score=85, job_salary=75000, ...)
        if not result.allowed:
            raise HTTPException(403, result.reason)
    """

    db: Session
    user_id: int
    candidate_id: int

    def _get_policy(self) -> Optional[AgentPolicy]:
        """Load the user's active policy."""
        return (
            self.db.query(AgentPolicy)
            .filter(
                AgentPolicy.user_id == self.user_id,
                AgentPolicy.is_active == True,  # noqa: E712
            )
            .first()
        )

    def _get_daily_application_count(self) -> int:
        """Count applications created today."""
        from ..models.application import Application

        today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        return (
            self.db.query(Application)
            .filter(
                Application.user_id == self.user_id,
                Application.created_at >= today_start,
            )
            .count()
        )

    def check_can_apply(
        self,
        job_score: float = 0,
        job_salary: Optional[float] = None,
        job_company: str = "",
        job_title: str = "",
        job_is_remote: Optional[bool] = None,
        experience_fit: str = "medium",
    ) -> PolicyCheckResult:
        """Check if the user can proceed with an application.

        Validates all policy constraints:
        - Daily application limit
        - Minimum match score
        - Salary floor
        - Company blacklist
        - Role whitelist
        - Remote-only filter
        """
        policy = self._get_policy()
        if not policy:
            # No policy = allow everything (default behavior)
            return PolicyCheckResult(allowed=True)

        # 1. Daily application limit
        daily_count = self._get_daily_application_count()
        if daily_count >= policy.max_applications_per_day:
            return PolicyCheckResult(
                allowed=False,
                reason=f"Daily application limit reached ({daily_count}/{policy.max_applications_per_day})",
                blocked_by="max_applications_per_day",
            )

        # 2. Minimum match score
        if job_score > 0 and job_score < policy.min_match_score:
            return PolicyCheckResult(
                allowed=False,
                reason=f"Job score {job_score:.0f} below minimum {policy.min_match_score:.0f}",
                blocked_by="min_match_score",
            )

        # 3. Salary floor
        if job_salary is not None and policy.min_salary is not None:
            if job_salary < policy.min_salary:
                return PolicyCheckResult(
                    allowed=False,
                    reason=f"Job salary {job_salary:.0f} below minimum {policy.min_salary:.0f}",
                    blocked_by="min_salary",
                )

        # 4. Company blacklist
        if job_company and policy.excluded_companies:
            excluded = [c.strip().lower() for c in policy.excluded_companies.split(",")]
            if job_company.lower() in excluded:
                return PolicyCheckResult(
                    allowed=False,
                    reason=f"Company '{job_company}' is blacklisted",
                    blocked_by="excluded_companies",
                )

        # 5. Role whitelist
        if job_title and policy.allowed_roles:
            allowed = [r.strip().lower() for r in policy.allowed_roles.split(",")]
            if not any(r in job_title.lower() for r in allowed):
                return PolicyCheckResult(
                    allowed=False,
                    reason=f"Role '{job_title}' not in allowed roles: {policy.allowed_roles}",
                    blocked_by="allowed_roles",
                )

        # 6. Remote-only filter
        if policy.remote_only and job_is_remote is False:
            return PolicyCheckResult(
                allowed=False,
                reason="Policy requires remote-only, but job is not remote",
                blocked_by="remote_only",
            )

        return PolicyCheckResult(allowed=True)

    def check_auto_apply_eligibility(
        self,
        job_score: float = 0,
        experience_fit: str = "medium",
    ) -> PolicyCheckResult:
        """Check if the job qualifies for auto-apply based on policy thresholds."""
        policy = self._get_policy()
        if not policy:
            return PolicyCheckResult(allowed=False, reason="No policy configured")

        # Must not require human approval
        if policy.require_human_approval:
            return PolicyCheckResult(
                allowed=False,
                reason="Policy requires human approval for all applications",
                blocked_by="require_human_approval",
            )

        # Check auto-apply score threshold
        if policy.auto_apply_if_score is not None:
            if job_score < policy.auto_apply_if_score:
                return PolicyCheckResult(
                    allowed=False,
                    reason=f"Job score {job_score:.0f} below auto-apply threshold {policy.auto_apply_if_score:.0f}",
                    blocked_by="auto_apply_if_score",
                )

        # Check auto-apply experience fit
        if policy.auto_apply_if_experience_fit is not None:
            fit_levels = {"high": 3, "medium": 2, "low": 1}
            required_fit = fit_levels.get(str(policy.auto_apply_if_experience_fit), 2)
            actual_fit = fit_levels.get(experience_fit, 2)
            if actual_fit < required_fit:
                return PolicyCheckResult(
                    allowed=False,
                    reason=f"Experience fit '{experience_fit}' below required '{policy.auto_apply_if_experience_fit}'",
                    blocked_by="auto_apply_if_experience_fit",
                )

        return PolicyCheckResult(allowed=True)

    def check_monthly_limit(self) -> PolicyCheckResult:
        """Check if the user has exceeded their subscription monthly limit."""
        subscription = (
            self.db.query(Subscription)
            .filter(
                Subscription.user_id == self.user_id,
            )
            .first()
        )

        if not subscription:
            return PolicyCheckResult(allowed=True)

        if subscription.monthly_applications >= subscription.max_applications_per_month:
            return PolicyCheckResult(
                allowed=False,
                reason=f"Monthly limit reached ({subscription.monthly_applications}/{subscription.max_applications_per_month})",
                blocked_by="subscription_monthly_limit",
            )

        return PolicyCheckResult(allowed=True)
