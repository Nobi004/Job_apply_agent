"""AI-powered question answerer for open-ended ATS questions.

Fills the gap where evidence store has no data — generates thoughtful
answers for culture fit, why this company, behavioral questions, etc.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from ..client import LLMClient
from ..prompts import render_prompt

logger = logging.getLogger(__name__)


class AIQuestionAnswerer:
    """Answer open-ended ATS questions using LLM."""

    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    def answer_question(
        self,
        question: str,
        candidate_background: Dict[str, Any],
        job_context: Optional[Dict[str, Any]] = None,
        additional_info: str = "",
        max_words: int = 300,
    ) -> Dict[str, Any]:
        """Answer a single open-ended question.

        Args:
            question: The ATS question text.
            candidate_background: Profile, skills, experiences.
            job_context: Job title, company, description.
            additional_info: Extra context for the answer.
            max_words: Maximum words in the answer.

        Returns:
            {"answer": str, "source": "ai"|"fallback"}
        """
        background_text = self._build_background(candidate_background)
        context_text = ""
        if job_context:
            context_text = (
                f"Applying for: {job_context.get('title', 'Unknown')} at "
                f"{job_context.get('company', 'Unknown')}\n"
                f"Job description: {job_context.get('description', '')[:1500]}"
            )

        prompt_data = render_prompt(
            "question_answer",
            question=question,
            context=context_text,
            candidate_background=background_text,
            additional_info=additional_info,
        )

        try:
            response = self.llm.generate(
                prompt=prompt_data["user"],
                system=prompt_data["system"],
                temperature=0.7,
                max_tokens=max_words * 2,
            )

            return {
                "answer": response.content,
                "source": "ai",
                "cached": response.cached,
                "model": response.model,
                "tokens_used": response.tokens_used,
            }
        except Exception as e:
            logger.warning("LLM question answering failed: %s", e)
            return {
                "answer": self._fallback_answer(question, candidate_background),
                "source": "fallback",
                "error": str(e),
            }

    def answer_batch(
        self,
        questions: List[Dict[str, Any]],
        candidate_background: Dict[str, Any],
        job_context: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Answer multiple questions."""
        results = []
        for q in questions:
            question_text = q.get("question") or q.get("label") or q.get("name", "")
            result = self.answer_question(
                question=question_text,
                candidate_background=candidate_background,
                job_context=job_context,
            )
            result["field_name"] = q.get("name", "")
            results.append(result)
        return results

    def _build_background(self, bg: Dict[str, Any]) -> str:
        parts = []
        parts.append(f"Name: {bg.get('name', 'Candidate')}")
        parts.append(f"Title: {bg.get('title', 'AI Engineer')}")
        parts.append(f"Years Experience: {bg.get('years_experience', 'N/A')}")
        parts.append(f"Location: {bg.get('location', 'Remote')}")

        skills = bg.get("skills", [])
        if skills:
            parts.append(f"Skills: {', '.join(skills[:15])}")

        experiences = bg.get("experiences", [])
        if experiences:
            parts.append("\nWork Experience:")
            for exp in experiences[:3]:
                role = exp.get("role", "Unknown")
                company = exp.get("company", "Unknown")
                parts.append(f"  - {role} at {company}")
                for a in exp.get("achievements", [])[:2]:
                    if isinstance(a, dict):
                        parts.append(f"    * {a.get('description', '')}")
                    else:
                        parts.append(f"    * {a}")

        education = bg.get("education", [])
        if education:
            parts.append("\nEducation:")
            for edu in education[:2]:
                parts.append(f"  - {edu.get('degree', '')} from {edu.get('institution', '')}")

        return "\n".join(parts)

    def _fallback_answer(self, question: str, bg: Dict[str, Any]) -> str:
        title = bg.get("title", "AI Engineer")
        return (
            f"As an {title}, I bring a strong combination of technical skills and "
            f"practical experience. I am passionate about building production AI systems "
            f"and continuously learning new technologies. I believe my background makes me "
            f"a strong fit for this role, and I would welcome the opportunity to discuss "
            f"how my skills align with your team's needs."
        )
