"""AI-powered job description parser.

Extracts structured data from raw job descriptions using LLM.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict

from ..client import LLMClient

logger = logging.getLogger(__name__)


class AIJobParser:
    """Parse job descriptions into structured data using LLM."""

    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    def parse(self, job_description: str) -> Dict[str, Any]:
        """Extract structured information from a job description.

        Returns:
            {
                "title": str,
                "company": str,
                "location": str,
                "salary_min": int|None,
                "salary_max": int|None,
                "experience_years": int|None,
                "skills": [str],
                "benefits": [str],
                "is_remote": bool,
                "is_visa_sponsored": bool,
                "employment_type": str,
            }
        """
        prompt = (
            f"Analyze this job description and extract structured information.\n\n"
            f"Job Description:\n{job_description[:3000]}\n\n"
            f"Return ONLY a valid JSON object with these fields:\n"
            f'{{"title": "string", "company": "string", "location": "string", '
            f'"salary_min": number|null, "salary_max": number|null, '
            f'"experience_years": number|null, "skills": ["string"], '
            f'"benefits": ["string"], "is_remote": boolean, '
            f'"is_visa_sponsored": boolean, "employment_type": "string"}}\n\n'
            f"Rules:\n"
            f"- salary_min/salary_max: annual USD or null if not mentioned\n"
            f"- experience_years: numeric years or null\n"
            f"- skills: list of key technical skills mentioned\n"
            f"- employment_type: full-time, part-time, contract, or internship\n"
            f"- is_visa_sponsored: true only if explicitly stated\n"
            f"- Return ONLY the JSON, no explanation"
        )

        try:
            response = self.llm.generate(
                prompt=prompt,
                system="Extract structured data from job descriptions. Return only valid JSON.",
                temperature=0.1,
                max_tokens=1000,
            )

            return self._parse_json_response(response.content)
        except Exception as e:
            logger.warning("LLM job parsing failed: %s", e)
            return self._fallback_parse(job_description, source="fallback")

    def extract_skills(self, job_description: str) -> Dict[str, Any]:
        """Extract just the skills from a job description."""
        prompt = (
            f"Extract all technical skills, tools, and technologies mentioned in this job description.\n\n"
            f"Job Description:\n{job_description[:2000]}\n\n"
            f'Return a JSON array of skill names, e.g.: ["Python", "PyTorch", "AWS"]\n'
            f"Return ONLY the JSON array, no explanation."
        )

        try:
            response = self.llm.generate(
                prompt=prompt,
                system="Extract technical skills from job descriptions. Return only a JSON array.",
                temperature=0.1,
                max_tokens=500,
            )

            skills = self._parse_json_array(response.content)
            return {"skills": skills, "source": "ai"}
        except Exception:
            return {"skills": self._fallback_skills(job_description), "source": "fallback"}

    def _parse_json_response(self, content: str) -> Dict[str, Any]:
        # Try to extract JSON from the response
        content = content.strip()

        # Find JSON object in the response
        json_match = re.search(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", content, re.DOTALL)
        if json_match:
            try:
                data = json.loads(json_match.group())
                data["source"] = "ai"
                return data  # type: ignore[no-any-return]
            except json.JSONDecodeError:
                pass

        # Try the entire content
        try:
            data = json.loads(content)
            data["source"] = "ai"
            return data  # type: ignore[no-any-return]
        except json.JSONDecodeError:
            pass

        # Last resort: try to fix common JSON issues
        fixed = content.replace("'", '"')
        fixed = re.sub(r",\s*}", "}", fixed)
        fixed = re.sub(r",\s*]", "]", fixed)
        try:
            data = json.loads(fixed)
            data["source"] = "ai"
            return data  # type: ignore[no-any-return]
        except json.JSONDecodeError:
            return self._fallback_parse(content, source="fallback")

    def _parse_json_array(self, content: str) -> list:
        content = content.strip()
        match = re.search(r"\[.*\]", content, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())  # type: ignore[no-any-return]
            except json.JSONDecodeError:
                pass
        return []

    def _fallback_parse(self, text: str, source: str = "fallback") -> Dict[str, Any]:
        text_lower = text.lower()

        # Basic skill extraction
        skill_keywords = [
            "python",
            "java",
            "javascript",
            "typescript",
            "react",
            "node",
            "aws",
            "gcp",
            "azure",
            "docker",
            "kubernetes",
            "sql",
            "nosql",
            "pytorch",
            "tensorflow",
            "llm",
            "nlp",
            "machine learning",
            "deep learning",
            "fastapi",
            "flask",
            "django",
            "postgresql",
            "mongodb",
            "redis",
            "git",
            "ci/cd",
            "linux",
            "terraform",
        ]
        skills = [s for s in skill_keywords if s in text_lower]

        # Basic remote detection
        is_remote = any(kw in text_lower for kw in ["remote", "work from home", "distributed"])

        return {
            "source": source,
            "title": "",
            "company": "",
            "location": "Remote" if is_remote else "",
            "salary_min": None,
            "salary_max": None,
            "experience_years": None,
            "skills": skills,
            "benefits": [],
            "is_remote": is_remote,
            "is_visa_sponsored": False,
            "employment_type": "full-time",
        }

    def _fallback_skills(self, text: str) -> list:
        text_lower = text.lower()
        skill_keywords = [
            "python",
            "java",
            "javascript",
            "typescript",
            "react",
            "node",
            "aws",
            "gcp",
            "azure",
            "docker",
            "kubernetes",
            "sql",
            "pytorch",
            "tensorflow",
            "llm",
            "nlp",
            "machine learning",
            "fastapi",
            "flask",
            "django",
            "postgresql",
            "mongodb",
        ]
        return [s for s in skill_keywords if s in text_lower]
