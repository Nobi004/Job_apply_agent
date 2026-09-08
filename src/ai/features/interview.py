"""AI-powered interview preparation engine.

Generates company-specific interview questions, answers, and prep materials.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from ..client import LLMClient
from ..prompts import render_prompt

logger = logging.getLogger(__name__)


class AIInterviewPrep:
    """Generate interview preparation materials using LLM."""

    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    def generate_prep_kit(
        self,
        job_title: str,
        company: str,
        industry: str = "",
        skills: Optional[List[str]] = None,
        job_description: str = "",
    ) -> Dict[str, Any]:
        """Generate a comprehensive interview prep kit.

        Returns:
            {
                "behavioral_questions": [{"question": str, "answer_framework": str, "key_points": [str]}],
                "technical_questions": [{"question": str, "answer_framework": str}],
                "questions_for_interviewer": [str],
                "company_talking_points": [str],
            }
        """
        skills_text = ", ".join(skills or [])

        prompt_data = render_prompt(
            "interview_prep",
            job_title=job_title,
            job_company=company,
            industry=industry or "Technology",
            skills=skills_text,
        )

        try:
            response = self.llm.generate(
                prompt=prompt_data["user"],
                system=prompt_data["system"],
                temperature=0.7,
                max_tokens=3000,
            )

            return self._parse_prep_kit(response.content, job_title, company)

        except Exception as e:
            logger.warning("LLM interview prep failed: %s", e)
            return self._fallback_prep_kit(job_title, company)

    def generate_behavioral_answers(
        self,
        questions: List[str],
        candidate_experiences: Optional[List[Dict]] = None,
    ) -> List[Dict[str, Any]]:
        """Generate STAR-format answers for behavioral questions."""
        experience_text = ""
        if candidate_experiences:
            parts = []
            for exp in candidate_experiences[:3]:
                parts.append(f"- {exp.get('role', 'Role')} at {exp.get('company', 'Company')}")
                for a in exp.get("achievements", [])[:3]:
                    if isinstance(a, dict):
                        parts.append(f"  * {a.get('description', '')}")
                    else:
                        parts.append(f"  * {a}")
            experience_text = "\n".join(parts)

        results = []
        for question in questions:
            prompt = (
                f"Answer this behavioral interview question using the STAR method.\n\n"
                f"Question: {question}\n\n"
                f"Candidate Experience:\n{experience_text}\n\n"
                f"Provide: Situation, Task, Action, Result. Keep it concise (150-250 words)."
            )

            try:
                response = self.llm.generate(
                    prompt=prompt,
                    system="Answer behavioral interview questions using the STAR method. Be specific and use real examples.",
                    temperature=0.6,
                    max_tokens=500,
                )
                results.append(
                    {
                        "question": question,
                        "answer": response.content,
                        "source": "ai",
                    }
                )
            except Exception as e:
                results.append(
                    {
                        "question": question,
                        "answer": f"I would describe a situation where I {question.lower().replace('?', '')}...",
                        "source": "fallback",
                        "error": str(e),
                    }
                )

        return results

    def _parse_prep_kit(self, content: str, job_title: str, company: str) -> Dict[str, Any]:
        """Parse LLM output into structured prep kit."""
        sections = content.split("\n\n")
        behavioral = []
        technical = []
        questions_for_them = []

        current_section = "unknown"
        for section in sections:
            section_lower = section.lower()
            if "behavioral" in section_lower or "star" in section_lower:
                current_section = "behavioral"
            elif "technical" in section_lower:
                current_section = "technical"
            elif "ask" in section_lower or "interviewer" in section_lower:
                current_section = "questions"

            lines = [l.strip() for l in section.split("\n") if l.strip()]
            for line in lines:
                if line.startswith(("- ", "• ", "* ")) or (len(line) > 10 and line[0].isdigit()):
                    text = line.lstrip("-•*0123456789. ")
                    if current_section == "behavioral":
                        behavioral.append(
                            {
                                "question": text,
                                "answer_framework": "STAR method",
                                "key_points": [],
                            }
                        )
                    elif current_section == "technical":
                        technical.append(
                            {
                                "question": text,
                                "answer_framework": "Technical explanation",
                            }
                        )
                    elif current_section == "questions":
                        questions_for_them.append(text)

        # Ensure minimum content
        if not behavioral:
            behavioral = [
                {
                    "question": "Tell me about yourself",
                    "answer_framework": "STAR method",
                    "key_points": ["Current role", "Key achievements", "Why this role"],
                },
                {
                    "question": "Why this company?",
                    "answer_framework": "Company research + personal alignment",
                    "key_points": ["Company mission", "Technical stack", "Growth opportunity"],
                },
            ]
        if not technical:
            technical = [
                {
                    "question": f"How would you approach building {job_title} systems?",
                    "answer_framework": "System design + practical experience",
                },
            ]
        if not questions_for_them:
            questions_for_them = [
                "What does success look like in this role in the first 90 days?",
                "What are the biggest technical challenges the team is facing?",
            ]

        return {
            "source": "ai",
            "behavioral_questions": behavioral,
            "technical_questions": technical,
            "questions_for_interviewer": questions_for_them,
            "company_talking_points": [f"Working on {job_title} at {company}"],
        }

    def _fallback_prep_kit(self, job_title: str, company: str) -> Dict[str, Any]:
        return {
            "source": "fallback",
            "behavioral_questions": [
                {
                    "question": "Tell me about yourself",
                    "answer_framework": "Present → Past → Future",
                    "key_points": ["Current role", "Relevant experience", "Why this role"],
                },
                {
                    "question": "Why do you want to work here?",
                    "answer_framework": "Company research + personal alignment",
                    "key_points": ["Mission", "Technical challenges", "Growth"],
                },
            ],
            "technical_questions": [
                {
                    "question": f"Describe your experience with {job_title}-related technologies",
                    "answer_framework": "Project → Architecture → Impact",
                },
            ],
            "questions_for_interviewer": [
                "What does success look like in this role?",
                "What are the team's biggest challenges right now?",
            ],
            "company_talking_points": [f"Excited about {company}'s work in AI"],
        }
