"""AI-powered resume bullet point generator.

Generates tailored resume bullets that match job descriptions.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from ..client import LLMClient
from ..prompts import render_prompt

logger = logging.getLogger(__name__)


class AIResumeBullets:
    """Generate tailored resume bullet points using LLM."""

    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    def generate_bullets(
        self,
        job_requirements: str,
        candidate_experience: Dict[str, Any],
        target_skills: Optional[List[str]] = None,
        num_bullets: int = 5,
    ) -> Dict[str, Any]:
        """Generate tailored resume bullet points.

        Args:
            job_requirements: Job description or requirements text.
            candidate_experience: Current experience dict with role, company, achievements.
            target_skills: Skills to emphasize.
            num_bullets: Number of bullets to generate.

        Returns:
            {"bullets": List[str], "source": "ai"|"fallback"}
        """
        experience_text = self._build_experience_text(candidate_experience)
        skills_text = ", ".join(target_skills or [])

        prompt_data = render_prompt(
            "resume_bullets",
            candidate_experience=experience_text,
            job_requirements=job_requirements[:2000],
            target_skills=skills_text,
        )

        try:
            response = self.llm.generate(
                prompt=prompt_data["user"],
                system=prompt_data["system"],
                temperature=0.6,
                max_tokens=1000,
            )

            bullets = self._parse_bullets(response.content, num_bullets)

            return {
                "bullets": bullets,
                "source": "ai",
                "cached": response.cached,
                "model": response.model,
                "tokens_used": response.tokens_used,
            }
        except Exception as e:
            logger.warning("LLM resume bullet generation failed: %s", e)
            return {
                "bullets": self._fallback_bullets(candidate_experience),
                "source": "fallback",
                "error": str(e),
            }

    def tailor_summary(
        self,
        job_description: str,
        candidate_profile: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Generate a tailored professional summary."""
        profile_text = (
            f"Title: {candidate_profile.get('title', 'AI Engineer')}\n"
            f"Experience: {candidate_profile.get('years_experience', 'N/A')} years\n"
            f"Skills: {', '.join(candidate_profile.get('skills', [])[:10])}\n"
            f"Location: {candidate_profile.get('location', 'Remote')}"
        )

        prompt = (
            f"Write a 2-3 sentence professional summary tailored for this role:\n\n"
            f"Job: {job_description[:1000]}\n\n"
            f"Candidate:\n{profile_text}\n\n"
            f"Requirements:\n"
            f"- 2-3 sentences max\n"
            f"- Start with title and years of experience\n"
            f"- Highlight most relevant skills for this specific role\n"
            f"- End with what you bring to the company"
        )

        try:
            response = self.llm.generate(
                prompt=prompt,
                system="You are a resume optimization expert. Write concise, impactful professional summaries.",
                temperature=0.6,
                max_tokens=300,
            )
            return {"summary": response.content, "source": "ai"}
        except Exception as e:
            return {
                "summary": f"{candidate_profile.get('title', 'AI Engineer')} with {candidate_profile.get('years_experience', '1.5')} years of experience.",
                "source": "fallback",
                "error": str(e),
            }

    def _build_experience_text(self, experience: Dict[str, Any]) -> str:
        parts = []
        parts.append(f"Role: {experience.get('role', 'Unknown')}")
        parts.append(f"Company: {experience.get('company', 'Unknown')}")
        parts.append(f"Duration: {experience.get('duration', 'N/A')}")

        achievements = experience.get("achievements", [])
        if achievements:
            parts.append("Key Achievements:")
            for a in achievements[:5]:
                if isinstance(a, dict):
                    parts.append(f"  - {a.get('description', a.get('text', str(a)))}")
                else:
                    parts.append(f"  - {a}")

        return "\n".join(parts)

    def _parse_bullets(self, content: str, max_bullets: int) -> List[str]:
        bullets = []
        for line in content.strip().split("\n"):
            line = line.strip()
            if not line:
                continue
            # Remove bullet markers
            for prefix in ["- ", "• ", "* ", "1. ", "2. ", "3. ", "4. ", "5. "]:
                if line.startswith(prefix):
                    line = line[len(prefix) :]
                    break
            if line:
                bullets.append(line)
            if len(bullets) >= max_bullets:
                break
        return bullets

    def _fallback_bullets(self, experience: Dict[str, Any]) -> List[str]:
        achievements = experience.get("achievements", [])
        bullets = []
        for a in achievements[:5]:
            if isinstance(a, dict):
                bullets.append(a.get("description", a.get("text", str(a))))
            else:
                bullets.append(str(a))
        return [b for b in bullets if b] or ["Contributed to key AI projects"]
