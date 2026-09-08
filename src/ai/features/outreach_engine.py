"""Outreach Engine — Personalized cold emails, follow-ups, LinkedIn messages.

Generates tailored outreach based on recipient profile, company context,
and job description. Returns outreach plans with multiple variants.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class OutreachVariant:
    channel: str  # cold_email, linkedin_dm, follow_up, referral_request
    subject: str = ""
    body: str = ""
    tone: str = "professional"  # professional, casual, enthusiastic
    call_to_action: str = ""


@dataclass
class OutreachPlan:
    recipient_name: str = ""
    recipient_role: str = ""
    company: str = ""
    variants: List[OutreachVariant] = field(default_factory=list)
    personalization_notes: List[str] = field(default_factory=list)
    timing_advice: str = ""
    source: str = "fallback"

    def to_dict(self) -> dict:
        return {
            "recipient_name": self.recipient_name,
            "recipient_role": self.recipient_role,
            "company": self.company,
            "variants": [
                {
                    "channel": v.channel,
                    "subject": v.subject,
                    "body": v.body,
                    "tone": v.tone,
                    "call_to_action": v.call_to_action,
                }
                for v in self.variants
            ],
            "personalization_notes": self.personalization_notes,
            "timing_advice": self.timing_advice,
            "source": self.source,
        }


class OutreachEngine:
    """Generate personalized outreach messages."""

    def __init__(self, llm_client=None):
        self._llm = llm_client

    def generate(
        self,
        recipient: Dict[str, Any],
        candidate_profile: Optional[Dict] = None,
        job_context: Optional[Dict] = None,
        channels: Optional[List[str]] = None,
        tone: str = "professional",
    ) -> OutreachPlan:
        """Generate personalized outreach plan.

        Args:
            recipient: {name, role, company, linkedin_url, shared_connections, recent_posts}.
            candidate_profile: {name, title, skills, experience_years, achievements}.
            job_context: {title, description, company} for context.
            channels: Which channels to generate (cold_email, linkedin_dm, follow_up).
            tone: Message tone.

        Returns:
            OutreachPlan with message variants.
        """
        channels = channels or ["cold_email", "linkedin_dm"]
        name = recipient.get("name", "")
        company = recipient.get("company", "")
        role = recipient.get("role", "")

        if self._llm:
            try:
                return self._generate_llm(recipient, candidate_profile, job_context, channels, tone)
            except Exception as e:
                logger.warning("LLM outreach generation failed: %s", e)

        return self._generate_rule_based(name, role, company, channels, tone, recipient, job_context)

    def _generate_llm(
        self,
        recipient: Dict,
        profile: Optional[Dict],
        job_ctx: Optional[Dict],
        channels: List[str],
        tone: str,
    ) -> OutreachPlan:
        import json

        prompt = (
            "Generate personalized outreach messages for job networking.\n\n"
            f"Recipient: {json.dumps(recipient)}\n"
            f"Candidate: {json.dumps(profile or {})}\n"
            f"Job Context: {json.dumps(job_ctx or {})}\n"
            f"Channels: {channels}\n"
            f"Tone: {tone}\n\n"
            "Return JSON with:\n"
            "- variants: [{channel, subject, body, tone, call_to_action}]\n"
            "- personalization_notes: [str]\n"
            "- timing_advice: str"
        )
        response = self._llm.generate(prompt, temperature=0.7, max_tokens=2000)
        data = json.loads(response)

        plan = OutreachPlan(
            recipient_name=recipient.get("name", ""),
            recipient_role=recipient.get("role", ""),
            company=recipient.get("company", ""),
            personalization_notes=data.get("personalization_notes", []),
            timing_advice=data.get("timing_advice", ""),
            source="ai",
        )
        for v in data.get("variants", []):
            plan.variants.append(OutreachVariant(**v))
        return plan

    def _generate_rule_based(
        self,
        name: str,
        role: str,
        company: str,
        channels: List[str],
        tone: str,
        recipient: Dict,
        job_ctx: Optional[Dict],
    ) -> OutreachPlan:
        plan = OutreachPlan(
            recipient_name=name,
            recipient_role=role,
            company=company,
            source="fallback",
        )

        shared = recipient.get("shared_connections", [])
        posts = recipient.get("recent_posts", [])
        job_title = (job_ctx or {}).get("title", "")

        # Personalization notes
        if shared:
            plan.personalization_notes.append(f"Reference mutual connection: {shared[0]}")
        if posts:
            plan.personalization_notes.append(f"Reference their recent post about: {posts[0].get('topic', '')}")
        if role:
            plan.personalization_notes.append(f"Recipient is {role} — tailor language to their function")

        # Cold email
        if "cold_email" in channels:
            subject = self._cold_email_subject(name, company, job_title)
            body = self._cold_email_body(name, role, company, shared, job_title)
            plan.variants.append(
                OutreachVariant(
                    channel="cold_email",
                    subject=subject,
                    body=body,
                    tone=tone,
                    call_to_action="Would you be open to a 15-minute chat?",
                )
            )

        # LinkedIn DM
        if "linkedin_dm" in channels:
            body = self._linkedin_dm_body(name, role, company, shared, job_title)
            plan.variants.append(
                OutreachVariant(
                    channel="linkedin_dm",
                    body=body,
                    tone=tone,
                    call_to_action="I'd love to connect and learn from your experience.",
                )
            )

        # Follow-up
        if "follow_up" in channels:
            body = self._follow_up_body(name, company)
            plan.variants.append(
                OutreachVariant(
                    channel="follow_up",
                    body=body,
                    tone=tone,
                    call_to_action="Happy to work around your schedule.",
                )
            )

        # Referral request
        if "referral_request" in channels:
            body = self._referral_body(name, company, job_title)
            plan.variants.append(
                OutreachVariant(
                    channel="referral_request",
                    body=body,
                    tone=tone,
                    call_to_action="I'd be grateful for any referral or advice.",
                )
            )

        plan.timing_advice = (
            "Send cold outreach Tuesday-Thursday, 8-10 AM recipient's timezone. "
            "Follow up after 3-5 business days if no response."
        )

        return plan

    def _cold_email_subject(self, name: str, company: str, job_title: str) -> str:
        if job_title:
            return f"Interest in {job_title} at {company}"
        return "Connecting from the AI/ML community"

    def _cold_email_body(
        self,
        name: str,
        role: str,
        company: str,
        shared: List,
        job_title: str,
    ) -> str:
        lines = [f"Hi {name},"]
        lines.append("")

        if shared:
            lines.append(
                f"I noticed we're both connected to {shared[0]} — "
                f"I've been following {company}'s work with great interest."
            )
        else:
            lines.append(f"I've been following {company}'s work and was impressed by your team's recent achievements.")

        lines.append("")

        if job_title:
            lines.append(
                f"I'm an AI Engineer exploring opportunities, and the {job_title} "
                f"role caught my attention. I'd love to learn more about the team "
                f"and what you're building."
            )
        else:
            lines.append(
                "I'm an AI Engineer with production experience in LLM systems, and I'm exploring new opportunities."
            )

        lines.extend(
            [
                "",
                "Would you be open to a brief 15-minute chat?",
                "",
                "Best regards",
            ]
        )
        return "\n".join(lines)

    def _linkedin_dm_body(
        self,
        name: str,
        role: str,
        company: str,
        shared: List,
        job_title: str,
    ) -> str:
        lines = [f"Hi {name},"]
        if shared:
            lines.append(
                f"I see we're both connected to {shared[0]}. I'm very interested in what {company} is building."
            )
        else:
            lines.append(f"I've been following {company}'s work and wanted to reach out.")
        if job_title:
            lines.append(f"I'm particularly interested in the {job_title} opportunity.")
        lines.append("Would you have time for a quick chat about your experience there?")
        return "\n".join(lines)

    def _follow_up_body(self, name: str, company: str) -> str:
        return (
            f"Hi {name},\n\n"
            f"I wanted to follow up on my earlier message about {company}. "
            f"I understand you're busy — if now isn't a good time, "
            f"no worries at all.\n\n"
            f"Happy to connect whenever works for you."
        )

    def _referral_body(self, name: str, company: str, job_title: str) -> str:
        target = job_title or "open role"
        return (
            f"Hi {name},\n\n"
            f"I'm applying for the {target} position at {company} and "
            f"wondered if you'd be comfortable providing a referral. "
            f"I've attached my resume for reference.\n\n"
            f"I'd be grateful for any support or advice you can offer."
        )
