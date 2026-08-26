"""Company Research Module.

Gathers and synthesizes information about companies for interview prep.
Uses LLM with fallback to basic web scraping patterns.
"""
import logging
import re
from dataclasses import dataclass, field
from typing import List, Optional

logger = logging.getLogger(__name__)


@dataclass
class CompanyProfile:
    name: str = ""
    industry: str = ""
    size: str = ""  # small, medium, large, enterprise
    founded: str = ""
    hq_location: str = ""
    tech_stack: List[str] = field(default_factory=list)
    culture_keywords: List[str] = field(default_factory=list)
    recent_news: List[str] = field(default_factory=list)
    glassdoor_rating: Optional[float] = None
    pros: List[str] = field(default_factory=list)
    cons: List[str] = field(default_factory=list)
    interview_tips: List[str] = field(default_factory=list)
    source: str = "fallback"

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "industry": self.industry,
            "size": self.size,
            "founded": self.founded,
            "hq_location": self.hq_location,
            "tech_stack": self.tech_stack,
            "culture_keywords": self.culture_keywords,
            "recent_news": self.recent_news,
            "glassdoor_rating": self.glassdoor_rating,
            "pros": self.pros,
            "cons": self.cons,
            "interview_tips": self.interview_tips,
            "source": self.source,
        }


class CompanyResearcher:
    """Research companies using LLM with fallback."""

    def __init__(self, llm_client=None):
        self._llm = llm_client

    def research(self, company_name: str, job_description: str = "") -> CompanyProfile:
        if self._llm:
            try:
                return self._research_llm(company_name, job_description)
            except Exception as e:
                logger.warning("LLM company research failed: %s", e)
        return self._research_fallback(company_name, job_description)

    def _research_llm(self, name: str, jd: str) -> CompanyProfile:
        prompt = (
            f"Research the company '{name}'. "
            f"Job context: {jd[:500] if jd else 'N/A'}\n"
            "Return JSON: {\"name\": str, \"industry\": str, \"size\": str "
            "(small/medium/large/enterprise), \"founded\": str, \"hq_location\": str, "
            "\"tech_stack\": [str], \"culture_keywords\": [str], \"recent_news\": [str], "
            "\"glassdoor_rating\": float|null, \"pros\": [str], \"cons\": [str], "
            "\"interview_tips\": [str]}"
        )
        import json
        response = self._llm.generate(prompt, temperature=0.2)
        data = json.loads(response)
        return CompanyProfile(name=name, source="ai", **{
            k: v for k, v in data.items() if k != "name"
        })

    def _research_fallback(self, name: str, jd: str) -> CompanyProfile:
        profile = CompanyProfile(name=name, source="fallback")

        # Infer tech stack from job description
        if jd:
            tech_patterns = [
                r'\b(python|java|javascript|typescript|golang|rust|c\+\+|ruby|php|swift|kotlin)\b',
                r'\b(react|angular|vue|nextjs|node\.?js|django|flask|fastapi|spring)\b',
                r'\b(aws|gcp|azure|docker|kubernetes|terraform)\b',
                r'\b(sql|postgresql|mysql|mongodb|redis)\b',
                r'\b(machine learning|deep learning|nlp|llm|genai|pytorch|tensorflow)\b',
            ]
            for pat in tech_patterns:
                matches = re.findall(pat, jd, re.I)
                profile.tech_stack.extend([m.lower() for m in matches])
            profile.tech_stack = list(dict.fromkeys(profile.tech_stack))

            # Infer culture
            if re.search(r'\b(fast.?paced|startup|move fast|ownership)\b', jd, re.I):
                profile.culture_keywords.append("fast-paced")
            if re.search(r'\b(work.?life.?balance|flexible|remote.?friendly)\b', jd, re.I):
                profile.culture_keywords.append("work-life-balance")
            if re.search(r'\b(collaborative|team.?oriented|cross.?functional)\b', jd, re.I):
                profile.culture_keywords.append("collaborative")

            # Visa sponsorship hints
            if re.search(r'(visa sponsorship|sponsor|h1b)', jd, re.I):
                profile.interview_tips.append("Ask about visa sponsorship timeline")

        # Generic interview tips based on company size hints
        profile.interview_tips.extend([
            f"Research {name}'s recent earnings calls and product launches",
            f"Prepare 3 questions about {name}'s engineering challenges",
            "Practice the STAR method for behavioral questions",
        ])

        return profile

    def generate_interview_prep(self, profile: CompanyProfile, role: str = "") -> dict:
        """Generate interview preparation materials from a company profile."""
        prep = {
            "company": profile.name,
            "role": role,
            "research_points": [],
            "questions_to_ask": [],
            "red_flags_to_discuss": [],
        }

        # Research points
        if profile.industry:
            prep["research_points"].append(f"Industry: {profile.industry}")
        if profile.tech_stack:
            prep["research_points"].append(f"Tech stack: {', '.join(profile.tech_stack[:10])}")
        if profile.recent_news:
            prep["research_points"].extend(
                [f"Recent: {n}" for n in profile.recent_news[:3]]
            )

        # Questions to ask
        prep["questions_to_ask"] = [
            f"What are {profile.name}'s biggest technical challenges right now?",
            f"How does the team measure success?",
            f"What does the onboarding process look like?",
            "What's the engineering team's roadmap for the next quarter?",
        ]

        # Red flags
        for con in profile.cons[:3]:
            prep["red_flags_to_discuss"].append(f"Potential concern: {con}")

        return prep
