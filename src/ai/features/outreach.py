"""AI-powered outreach message generator.

Generates personalized LinkedIn and email outreach messages using LLM.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from ..client import LLMClient
from ..prompts import render_prompt

logger = logging.getLogger(__name__)


class AIOutreachGenerator:
    """Generate personalized outreach messages using LLM."""

    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    def generate_message(
        self,
        outreach_type: str,
        recipient_name: str,
        recipient_role: Optional[str] = None,
        company: Optional[str] = None,
        job_title: Optional[str] = None,
        context: str = "",
        shared_interest: str = "",
        tone: str = "professional",
        user_name: Optional[str] = None,
        user_title: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Generate a personalized outreach message.

        Args:
            outreach_type: recruiter_intro, hiring_manager, connection_request,
                          follow_up, thank_you, referral_request, informational.
            recipient_name: Name of the person being contacted.
            recipient_role: Their job title/role.
            company: Their company.
            job_title: Relevant job title.
            context: Additional context.
            shared_interest: Mutual connection or interest.
            tone: professional, warm, casual.
            user_name: Sender's name.
            user_title: Sender's title.

        Returns:
            {"message": str, "subject": str|None, "source": "ai"|"fallback"}
        """
        prompt_data = render_prompt(
            "outreach_message",
            outreach_type=outreach_type.replace("_", " "),
            recipient_name=recipient_name,
            recipient_role=recipient_role or "Unknown",
            company=company or "Unknown",
            context=context,
            shared_interest=shared_interest,
            tone=tone,
        )

        # Prepend user info to prompt
        user_context = ""
        if user_name:
            user_context = f"Sender: {user_name}"
            if user_title:
                user_context += f", {user_title}"
            user_context += "\n\n"

        try:
            response = self.llm.generate(
                prompt=user_context + prompt_data["user"],
                system=prompt_data["system"],
                temperature=0.7,
                max_tokens=500,
            )

            subject = self._extract_subject(response.content, outreach_type)

            return {
                "message": response.content,
                "subject": subject,
                "source": "ai",
                "cached": response.cached,
                "model": response.model,
                "tokens_used": response.tokens_used,
            }
        except Exception as e:
            logger.warning("LLM outreach generation failed: %s", e)
            return {
                "message": self._fallback_message(outreach_type, recipient_name, company),
                "subject": f"Connection - {company or 'your company'}",
                "source": "fallback",
                "error": str(e),
            }

    def generate_follow_up(
        self,
        original_context: str,
        days_since: int,
        recipient_name: str,
        company: Optional[str] = None,
        tone: str = "professional",
    ) -> Dict[str, Any]:
        """Generate a follow-up message."""
        prompt = (
            f"Write a follow-up message for a job application.\n\n"
            f"Original context: {original_context}\n"
            f"Days since application: {days_since}\n"
            f"Recipient: {recipient_name}\n"
            f"Company: {company or 'Unknown'}\n"
            f"Tone: {tone}\n\n"
            f"Keep it short (under 100 words), professional, and not pushy. "
            f"Reference the original interaction."
        )

        try:
            response = self.llm.generate(
                prompt=prompt,
                system="Write concise, professional follow-up messages. Never be pushy or entitled.",
                temperature=0.7,
                max_tokens=300,
            )
            return {"message": response.content, "source": "ai"}
        except Exception as e:
            return {
                "message": f"Hi {recipient_name}, I wanted to follow up on my application. I remain very interested in the opportunity.",
                "source": "fallback",
                "error": str(e),
            }

    def _extract_subject(self, message: str, outreach_type: str) -> Optional[str]:
        if outreach_type in ("recruiter_intro", "hiring_manager", "referral_request"):
            lines = message.strip().split("\n")
            first_line = lines[0].strip()
            if len(first_line) < 100 and not first_line.startswith("Dear"):
                return first_line
        return None

    def _fallback_message(self, outreach_type: str, name: str, company: Optional[str]) -> str:
        company_text = company or "your company"
        if outreach_type == "recruiter_intro":
            return f"Hi {name}, I'm reaching out regarding opportunities at {company_text}. I'd love to connect and discuss how my skills might fit your team."
        elif outreach_type == "follow_up":
            return f"Hi {name}, I wanted to follow up on my application. I remain very interested in the opportunity at {company_text}."
        else:
            return (
                f"Hi {name}, I hope you're doing well. I'd love to connect regarding opportunities at {company_text}."
            )
