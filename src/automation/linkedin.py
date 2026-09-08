"""LinkedIn Automation — Browser-based LinkedIn interaction.

Provides structured LinkedIn message templates, connection request logic,
and interaction tracking. Browser automation (Playwright) is optional.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class LinkedInInteraction:
    interaction_type: str  # connection_request, message, endorsement, comment
    recipient_name: str = ""
    recipient_url: str = ""
    message: str = ""
    sent_at: float = 0.0
    status: str = "pending"  # pending, sent, failed, responded
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LinkedInStrategy:
    connection_requests: List[Dict] = field(default_factory=list)
    messages: List[Dict] = field(default_factory=list)
    endorsements: List[Dict] = field(default_factory=list)
    daily_limits: Dict[str, int] = field(default_factory=dict)
    schedule: str = ""
    source: str = "fallback"

    def to_dict(self) -> dict:
        return {
            "connection_requests": self.connection_requests,
            "messages": self.messages,
            "endorsements": self.endorsements,
            "daily_limits": self.daily_limits,
            "schedule": self.schedule,
            "source": self.source,
        }


class LinkedInAutomation:
    """Manage LinkedIn outreach strategy and tracking."""

    DAILY_LIMITS = {
        "connection_requests": 20,
        "messages": 50,
        "endorsements": 25,
        "profile_views": 100,
    }

    def __init__(self, llm_client=None):
        self._llm = llm_client
        self._interactions: List[LinkedInInteraction] = []
        self._daily_counts: Dict[str, int] = {}

    def plan_outreach(
        self,
        target_profiles: List[Dict[str, Any]],
        candidate_profile: Optional[Dict] = None,
    ) -> LinkedInStrategy:
        """Plan LinkedIn outreach for a list of target profiles.

        Args:
            target_profiles: [{name, url, role, company, shared_connections}].
            candidate_profile: {name, title, skills}.

        Returns:
            LinkedInStrategy with action items.
        """
        if self._llm:
            try:
                return self._plan_llm(target_profiles, candidate_profile)
            except Exception as e:
                logger.warning("LLM LinkedIn planning failed: %s", e)

        return self._plan_rule_based(target_profiles, candidate_profile)

    def _plan_llm(self, targets: List[Dict], profile: Optional[Dict]) -> LinkedInStrategy:
        import json

        prompt = (
            "Plan LinkedIn outreach for these target profiles.\n\n"
            f"Targets: {json.dumps(targets[:10])}\n"
            f"Candidate: {json.dumps(profile or {})}\n\n"
            "Return JSON with:\n"
            "- connection_requests: [{name, url, message}]\n"
            "- messages: [{name, url, message}]\n"
            "- endorsements: [{name, url, skills}]\n"
            "- daily_limits: {type: count}\n"
            "- schedule: str"
        )
        response = self._llm.generate(prompt, temperature=0.5, max_tokens=1500)
        data = json.loads(response)
        return LinkedInStrategy(
            connection_requests=data.get("connection_requests", []),
            messages=data.get("messages", []),
            endorsements=data.get("endorsements", []),
            daily_limits=data.get("daily_limits", self.DAILY_LIMITS),
            schedule=data.get("schedule", ""),
            source="ai",
        )

    def _plan_rule_based(self, targets: List[Dict], profile: Optional[Dict]) -> LinkedInStrategy:
        strategy = LinkedInStrategy(
            daily_limits=self.DAILY_LIMITS.copy(),
            schedule="Tuesday-Thursday, 8-10 AM target timezone",
            source="fallback",
        )

        for t in targets:
            name = t.get("name", "")
            url = t.get("url", t.get("linkedin_url", ""))
            shared = t.get("shared_connections", [])

            # Connection request
            cr_msg = f"Hi {name}"
            if shared:
                cr_msg += f" — I see we're both connected to {shared[0]}"
            cr_msg += ". I'd love to connect and learn about your work."

            strategy.connection_requests.append(
                {
                    "name": name,
                    "url": url,
                    "message": cr_msg,
                }
            )

            # Follow-up message
            msg = f"Thanks for connecting, {name}! "
            role = t.get("role", "")
            company = t.get("company", "")
            if role and company:
                msg += f"I'm very interested in what {company} is doing. "
                msg += f"As an AI engineer, I'd love to hear about your experience as {role}."
            else:
                msg += "I'd love to hear about your experience and any advice you might have."
            strategy.messages.append({"name": name, "url": url, "message": msg})

            # Endorsements
            skills = t.get("skills_to_endorse", [])
            if skills:
                strategy.endorsements.append(
                    {
                        "name": name,
                        "url": url,
                        "skills": skills,
                    }
                )

        return strategy

    def record_interaction(
        self,
        interaction_type: str,
        recipient_name: str = "",
        recipient_url: str = "",
        message: str = "",
        **metadata,
    ) -> LinkedInInteraction:
        """Record a LinkedIn interaction."""
        interaction = LinkedInInteraction(
            interaction_type=interaction_type,
            recipient_name=recipient_name,
            recipient_url=recipient_url,
            message=message,
            sent_at=time.time(),
            metadata=metadata,
        )
        self._interactions.append(interaction)
        return interaction

    def check_daily_limit(self, interaction_type: str) -> bool:
        """Check if we're within daily limits."""
        limit = self.DAILY_LIMITS.get(interaction_type, 100)
        count = self._daily_counts.get(interaction_type, 0)
        return count < limit

    def get_interaction_history(self, interaction_type: Optional[str] = None) -> List[LinkedInInteraction]:
        """Get interaction history, optionally filtered by type."""
        if interaction_type:
            return [i for i in self._interactions if i.interaction_type == interaction_type]
        return self._interactions.copy()

    def get_stats(self) -> Dict[str, int]:
        """Get interaction statistics."""
        stats: Dict[str, int] = {}
        for i in self._interactions:
            stats[i.interaction_type] = stats.get(i.interaction_type, 0) + 1
        return stats
