"""AI-powered job match explainer.

Generates natural language explanations of why a job matches (or doesn't match) a candidate.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from ..client import LLMClient
from ..prompts import render_prompt

logger = logging.getLogger(__name__)


class AIJobExplainer:
    """Explain job matches using LLM."""

    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    def explain_match(
        self,
        job_title: str,
        company: str,
        requirements: str,
        candidate_skills: list,
        candidate_experience: str,
        candidate_location: str = "",
        candidate_salary_range: str = "",
        match_score: int = 0,
    ) -> Dict[str, Any]:
        """Explain why a job matches or doesn't match a candidate.

        Args:
            job_title: Job title.
            company: Company name.
            requirements: Job requirements text.
            candidate_skills: List of candidate skills.
            candidate_experience: Candidate experience summary.
            candidate_location: Candidate location.
            candidate_salary_range: Expected salary range.
            match_score: Fit score (0-100).

        Returns:
            {"explanation": str, "strengths": [str], "gaps": [str], "recommendation": str}
        """
        skills_text = ", ".join(candidate_skills[:15])

        prompt_data = render_prompt(
            "explain_match",
            job_title=job_title,
            company=company,
            requirements=requirements[:1500],
            candidate_skills=skills_text,
            candidate_experience=candidate_experience,
            candidate_location=candidate_location,
            candidate_salary_range=candidate_salary_range,
            match_score=str(match_score),
        )

        try:
            response = self.llm.generate(
                prompt=prompt_data["user"],
                system=prompt_data["system"],
                temperature=0.5,
                max_tokens=800,
            )

            return self._parse_explanation(response.content, match_score)

        except Exception as e:
            logger.warning("LLM job explanation failed: %s", e)
            return self._fallback_explanation(
                job_title, company, match_score, candidate_skills
            )

    def generate_application_priority_reason(
        self,
        job_title: str,
        company: str,
        match_score: int,
        strengths: list,
    ) -> str:
        """Generate a one-line priority reason."""
        prompt = (
            f"Generate a one-line reason why this job should be prioritized for application.\n\n"
            f"Job: {job_title} at {company}\n"
            f"Match Score: {match_score}/100\n"
            f"Key Strengths: {', '.join(strengths[:5])}\n\n"
            f"Return ONLY the one-line reason, no quotes or explanation."
        )

        try:
            response = self.llm.generate(
                prompt=prompt,
                system="Generate concise job application priority reasons.",
                temperature=0.5,
                max_tokens=100,
            )
            return response.content.strip().strip('"').strip("'")
        except Exception:
            return f"Strong match ({match_score}/100) with relevant skills in {', '.join(strengths[:3])}"

    def _parse_explanation(self, content: str, match_score: int) -> Dict[str, Any]:
        lines = content.strip().split("\n")
        explanation_lines = []
        strengths = []
        gaps = []
        recommendation = ""

        current_section = "explanation"
        for line in lines:
            line = line.strip()
            if not line:
                continue

            lower = line.lower()
            if "strength" in lower and ("：" in line or ":" in line or "-" in line):
                current_section = "strengths"
                continue
            elif "gap" in lower or "weakness" in lower or "improve" in lower:
                current_section = "gaps"
                continue
            elif "recommend" in lower:
                current_section = "recommendation"
                continue

            clean = line.lstrip("-•*0123456789. ")

            if current_section == "strengths":
                strengths.append(clean)
            elif current_section == "gaps":
                gaps.append(clean)
            elif current_section == "recommendation":
                recommendation += clean + " "
            else:
                explanation_lines.append(clean)

        return {
            "source": "ai",
            "explanation": " ".join(explanation_lines) or content[:500],
            "strengths": strengths[:5],
            "gaps": gaps[:3],
            "recommendation": recommendation.strip() or self._default_recommendation(match_score),
        }

    def _default_recommendation(self, score: int) -> str:
        if score >= 80:
            return "Strong match — apply immediately"
        elif score >= 60:
            return "Good match — worth applying"
        elif score >= 40:
            return "Moderate match — apply if interested"
        else:
            return "Weak match — consider carefully"

    def _fallback_explanation(
        self, title: str, company: str, score: int, skills: list
    ) -> Dict[str, Any]:
        if score >= 70:
            explanation = f"This {title} role at {company} aligns well with your AI engineering background."
            strengths = ["Relevant technical skills", "Experience with production systems"]
            gaps = []
            recommendation = "Strong match — apply immediately"
        elif score >= 50:
            explanation = f"This {title} role at {company} partially matches your profile."
            strengths = ["Transferable skills"]
            gaps = ["May need to learn specific technologies"]
            recommendation = "Good match — worth applying"
        else:
            explanation = f"This {title} role at {company} has limited overlap with your current skills."
            strengths = []
            gaps = ["Significant skill gaps"]
            recommendation = "Consider carefully before applying"

        return {
            "source": "fallback",
            "explanation": explanation,
            "strengths": strengths,
            "gaps": gaps,
            "recommendation": recommendation,
        }
