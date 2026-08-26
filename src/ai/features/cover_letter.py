"""AI-powered cover letter generator.

Replaces template-based generation with LLM-powered personalized letters.
Falls back to existing CoverLetterEvidenceEngine if LLM unavailable.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from ..client import LLMClient, LLMResponse
from ..prompts import render_prompt

logger = logging.getLogger(__name__)


class AICoverLetterGenerator:
    """Generate personalized cover letters using LLM."""

    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    def generate(
        self,
        job: Dict[str, Any],
        candidate_profile: Dict[str, Any],
        candidate_experiences: Optional[List[Dict]] = None,
        candidate_skills: Optional[List[str]] = None,
        style_samples: Optional[List[str]] = None,
        tone: str = "professional",
    ) -> Dict[str, Any]:
        """Generate an AI-powered cover letter.

        Args:
            job: Job dict with title, company, description.
            candidate_profile: Name, email, years_experience, title, etc.
            candidate_experiences: List of experience dicts.
            candidate_skills: List of skill names.
            style_samples: Writing samples for style matching.
            tone: "professional", "warm", "casual".

        Returns:
            {"letter": str, "source": "ai"|"fallback", "cached": bool}
        """
        # Build candidate profile text
        profile_text = self._build_profile_text(
            candidate_profile, candidate_experiences, candidate_skills
        )

        # Build job text
        job_text = (
            f"Title: {job.get('title', 'Unknown')}\n"
            f"Company: {job.get('company', 'Unknown')}\n"
            f"Description: {job.get('description', '')[:2000]}"
        )

        # Render prompt
        prompt_data = render_prompt(
            "cover_letter",
            candidate_profile=profile_text,
            job_title=job.get("title", "the position"),
            job_company=job.get("company", "your company"),
            job_description=job_text,
        )

        try:
            response = self.llm.generate(
                prompt=prompt_data["user"],
                system=prompt_data["system"],
                temperature=0.7,
                max_tokens=1500,
            )

            return {
                "letter": response.content,
                "source": "ai",
                "cached": response.cached,
                "model": response.model,
                "tokens_used": response.tokens_used,
                "cost_usd": response.cost_usd,
            }
        except Exception as e:
            logger.warning("LLM cover letter generation failed: %s", e)
            return {
                "letter": self._fallback_letter(job, candidate_profile),
                "source": "fallback",
                "cached": False,
                "error": str(e),
            }

    def _build_profile_text(
        self,
        profile: Dict[str, Any],
        experiences: Optional[List[Dict]] = None,
        skills: Optional[List[str]] = None,
    ) -> str:
        parts = []
        parts.append(f"Name: {profile.get('name', 'Candidate')}")
        parts.append(f"Title: {profile.get('title', 'AI Engineer')}")
        parts.append(f"Years Experience: {profile.get('years_experience', 'N/A')}")
        parts.append(f"Location: {profile.get('location', 'Remote')}")

        if skills:
            parts.append(f"Key Skills: {', '.join(skills[:10])}")

        if experiences:
            parts.append("\nRecent Experience:")
            for exp in experiences[:2]:
                parts.append(f"  - {exp.get('role', 'Role')} at {exp.get('company', 'Company')}")
                achievements = exp.get("achievements", [])
                for a in achievements[:3]:
                    if isinstance(a, dict):
                        parts.append(f"    * {a.get('description', '')}")
                    else:
                        parts.append(f"    * {a}")

        return "\n".join(parts)

    def _fallback_letter(self, job: Dict, profile: Dict) -> str:
        title = job.get("title", "the position")
        company = job.get("company", "your company")
        name = profile.get("name", "Applicant")

        return (
            f"Dear Hiring Manager,\n\n"
            f"I am writing to express my interest in the {title} role at {company}. "
            f"With my background in AI engineering, I believe I would be a strong "
            f"fit for this position.\n\n"
            f"I look forward to discussing this opportunity with you.\n\n"
            f"Best regards,\n{name}"
        )
