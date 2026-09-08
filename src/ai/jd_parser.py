"""LLM-powered Job Description Parser.

Extracts structured data from job descriptions using LLM with fallback to regex.
"""

import logging
import re
from dataclasses import dataclass, field
from typing import List, Optional

logger = logging.getLogger(__name__)


@dataclass
class JobRequirement:
    text: str
    category: str = "general"  # required, preferred, nice_to_have


@dataclass
class ParsedJobDescription:
    title: str = ""
    company: str = ""
    location: str = ""
    remote: Optional[bool] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: str = "USD"
    experience_level: str = ""  # junior, mid, senior, lead, executive
    employment_type: str = ""  # full_time, part_time, contract, internship
    summary: str = ""
    responsibilities: List[str] = field(default_factory=list)
    requirements: List[JobRequirement] = field(default_factory=list)
    skills: List[str] = field(default_factory=list)
    benefits: List[str] = field(default_factory=list)
    visa_sponsorship: Optional[bool] = None
    source: str = "fallback"

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "company": self.company,
            "location": self.location,
            "remote": self.remote,
            "salary_min": self.salary_min,
            "salary_max": self.salary_max,
            "salary_currency": self.salary_currency,
            "experience_level": self.experience_level,
            "employment_type": self.employment_type,
            "summary": self.summary,
            "responsibilities": self.responsibilities,
            "requirements": [{"text": r.text, "category": r.category} for r in self.requirements],
            "skills": self.skills,
            "benefits": self.benefits,
            "visa_sponsorship": self.visa_sponsorship,
            "source": self.source,
        }


class JobDescriptionParser:
    """Parse job descriptions using LLM with fallback to regex."""

    def __init__(self, llm_client=None):
        self._llm = llm_client

    def parse(self, text: str) -> ParsedJobDescription:
        if self._llm:
            try:
                return self._parse_llm(text)
            except Exception as e:
                logger.warning("LLM parsing failed, using fallback: %s", e)
        return self._parse_regex(text)

    def _parse_llm(self, text: str) -> ParsedJobDescription:
        prompt = (
            "Extract structured data from this job description. "
            "Return JSON with: title, company, location, remote (bool), "
            "salary_min, salary_max, salary_currency, experience_level "
            "(junior/mid/senior/lead/executive), employment_type "
            "(full_time/part_time/contract/internship), summary, "
            "responsibilities (list), requirements (list of {text, category}), "
            "skills (list), benefits (list), visa_sponsorship (bool or null).\n\n"
            f"Job Description:\n{text[:3000]}"
        )
        response = self._llm.generate(prompt, temperature=0.1)
        import json

        data = json.loads(response)
        return ParsedJobDescription(
            title=data.get("title", ""),
            company=data.get("company", ""),
            location=data.get("location", ""),
            remote=data.get("remote"),
            salary_min=data.get("salary_min"),
            salary_max=data.get("salary_max"),
            salary_currency=data.get("salary_currency", "USD"),
            experience_level=data.get("experience_level", ""),
            employment_type=data.get("employment_type", ""),
            summary=data.get("summary", ""),
            responsibilities=data.get("responsibilities", []),
            requirements=[JobRequirement(**r) for r in data.get("requirements", [])],
            skills=data.get("skills", []),
            benefits=data.get("benefits", []),
            visa_sponsorship=data.get("visa_sponsorship"),
            source="ai",
        )

    def _parse_regex(self, text: str) -> ParsedJobDescription:
        result = ParsedJobDescription(source="fallback")
        lines = text.split("\n")

        # Title: first non-empty line
        for line in lines:
            if line.strip():
                result.title = line.strip()[:120]
                break

        # Location
        loc_match = re.search(
            r"(?:location|based in|office)\s*[:\-]?\s*(.+)",
            text,
            re.I,
        )
        if loc_match:
            result.location = loc_match.group(1).strip()[:100]

        # Remote
        if re.search(r"\b(remote|work from home|wfh|distributed|anywhere)\b", text, re.I):
            result.remote = True
        elif re.search(r"\b(on-site|onsite|in-office|in office)\b", text, re.I):
            result.remote = False

        # Salary
        sal_match = re.search(
            r"\$?([\d,]+)\s*[\-–to]+\s*\$?([\d,]+)",
            text,
        )
        if sal_match:
            result.salary_min = int(sal_match.group(1).replace(",", ""))
            result.salary_max = int(sal_match.group(2).replace(",", ""))

        # Experience level
        text_lower = text.lower()
        if any(kw in text_lower for kw in ["senior", "sr.", "lead", "principal", "staff"]):
            result.experience_level = "senior"
        elif any(kw in text_lower for kw in ["junior", "jr.", "entry level", "entry-level", "associate"]):
            result.experience_level = "junior"
        elif any(kw in text_lower for kw in ["mid-level", "mid level", "intermediate"]):
            result.experience_level = "mid"
        elif any(kw in text_lower for kw in ["executive", "director", "vp", "head of"]):
            result.experience_level = "executive"

        # Employment type
        if re.search(r"\b(full.time|full time|permanent)\b", text_lower):
            result.employment_type = "full_time"
        elif re.search(r"\b(part.time|part time)\b", text_lower):
            result.employment_type = "part_time"
        elif re.search(r"\b(contract|freelance|consultant|1099)\b", text_lower):
            result.employment_type = "contract"
        elif re.search(r"\b(intern|internship|co-op)\b", text_lower):
            result.employment_type = "internship"

        # Skills extraction
        skill_patterns = [
            r"(?:python|java|javascript|typescript|golang|rust|c\+\+|ruby|php|swift|kotlin)",
            r"(?:react|angular|vue|nextjs|node\.?js|django|flask|fastapi|spring|rails)",
            r"(?:aws|gcp|azure|docker|kubernetes|terraform|ci/cd)",
            r"(?:sql|postgresql|mysql|mongodb|redis|elasticsearch)",
            r"(?:machine learning|deep learning|nlp|computer vision|llm|genai)",
        ]
        for pat in skill_patterns:
            matches = re.findall(pat, text, re.I)
            result.skills.extend([m.lower() for m in matches])
        result.skills = list(dict.fromkeys(result.skills))  # deduplicate preserving order

        # Visa sponsorship
        if re.search(r"(visa sponsorship|sponsor visa|will sponsor|h1b|h-1b)", text_lower):
            result.visa_sponsorship = True
        elif re.search(r"(no sponsorship|cannot sponsor|must be authorized|no visa)", text_lower):
            result.visa_sponsorship = False

        return result
