"""AI-powered Skill Gap Analyzer.

Compares candidate skills against job requirements to identify gaps
and suggest learning priorities.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class SkillMatch:
    skill: str
    matched: bool
    category: str = "unknown"  # technical, soft, domain, tool
    proficiency: str = ""  # beginner, intermediate, advanced, expert
    in_resume: bool = False


@dataclass
class SkillGapReport:
    matched_skills: List[SkillMatch] = field(default_factory=list)
    missing_skills: List[SkillMatch] = field(default_factory=list)
    partial_matches: List[Dict[str, Any]] = field(default_factory=list)
    learning_suggestions: List[Dict[str, Any]] = field(default_factory=list)
    overall_match_pct: float = 0.0
    critical_gaps: List[str] = field(default_factory=list)
    source: str = "fallback"

    def to_dict(self) -> dict:
        return {
            "matched_skills": [
                {
                    "skill": m.skill,
                    "matched": m.matched,
                    "category": m.category,
                    "proficiency": m.proficiency,
                    "in_resume": m.in_resume,
                }
                for m in self.matched_skills
            ],
            "missing_skills": [
                {
                    "skill": m.skill,
                    "matched": m.matched,
                    "category": m.category,
                    "proficiency": m.proficiency,
                    "in_resume": m.in_resume,
                }
                for m in self.missing_skills
            ],
            "partial_matches": self.partial_matches,
            "learning_suggestions": self.learning_suggestions,
            "overall_match_pct": self.overall_match_pct,
            "critical_gaps": self.critical_gaps,
            "source": self.source,
        }


# ── Skill taxonomy for categorization ──────────────────────────────────

_SKILL_CATEGORIES = {
    "language": [
        "python",
        "java",
        "javascript",
        "typescript",
        "golang",
        "go",
        "rust",
        "c++",
        "c#",
        "ruby",
        "php",
        "swift",
        "kotlin",
        "scala",
        "r",
    ],
    "framework": [
        "react",
        "angular",
        "vue",
        "nextjs",
        "next.js",
        "node.js",
        "nodejs",
        "django",
        "flask",
        "fastapi",
        "spring",
        "rails",
        "express",
        "pytorch",
        "tensorflow",
        "keras",
        "scikit-learn",
        "huggingface",
    ],
    "cloud": [
        "aws",
        "gcp",
        "azure",
        "docker",
        "kubernetes",
        "terraform",
        "ci/cd",
        "jenkins",
        "github actions",
        "gitlab ci",
    ],
    "database": [
        "sql",
        "postgresql",
        "mysql",
        "mongodb",
        "redis",
        "elasticsearch",
        "dynamodb",
        "cassandra",
        "neo4j",
        "snowflake",
    ],
    "ai_ml": [
        "machine learning",
        "deep learning",
        "nlp",
        "computer vision",
        "llm",
        "genai",
        "generative ai",
        "transformers",
        "bert",
        "gpt",
        "langchain",
        "rag",
        "fine-tuning",
        "mlops",
    ],
    "soft": [
        "communication",
        "teamwork",
        "leadership",
        "problem solving",
        "critical thinking",
        "time management",
        "collaboration",
    ],
}

# ── Learning resource mapping ──────────────────────────────────────────

_LEARNING_RESOURCES = {
    "python": {
        "type": "course",
        "name": "Python for Data Science",
        "url": "https://www.coursera.org/specializations/python",
    },
    "react": {
        "type": "course",
        "name": "React - The Complete Guide",
        "url": "https://www.udemy.com/course/react-the-complete-guide-incl-redux/",
    },
    "aws": {"type": "certification", "name": "AWS Solutions Architect", "url": "https://aws.amazon.com/certification/"},
    "docker": {"type": "course", "name": "Docker for Beginners", "url": "https://www.youtube.com/watch?v=fqMOX6JJhGo"},
    "kubernetes": {
        "type": "certification",
        "name": "CKA Certification",
        "url": "https://www.cncf.io/certification/cka/",
    },
    "machine learning": {
        "type": "course",
        "name": "ML Specialization",
        "url": "https://www.coursera.org/specializations/machine-learning-introduction",
    },
    "pytorch": {"type": "course", "name": "PyTorch for Deep Learning", "url": "https://www.pytorch.org/tutorials/"},
    "sql": {"type": "practice", "name": "SQLZoo", "url": "https://sqlzoo.net/"},
    "terraform": {
        "type": "certification",
        "name": "HashiCorp Terraform Associate",
        "url": "https://www.hashicorp.com/certification/terraform-associate",
    },
    "fastapi": {"type": "docs", "name": "FastAPI Official Tutorial", "url": "https://fastapi.tiangolo.com/tutorial/"},
}


class SkillGapAnalyzer:
    """Analyze skill gaps between candidate and job requirements."""

    def __init__(self, llm_client=None):
        self._llm = llm_client

    def analyze(
        self,
        candidate_skills: List[str],
        job_description: str,
        candidate_resume: str = "",
        proficiency_map: Optional[Dict[str, str]] = None,
    ) -> SkillGapReport:
        """Analyze skill gaps between candidate and job.

        Args:
            candidate_skills: List of candidate's known skills.
            job_description: Target job description text.
            candidate_resume: Optional resume text for additional context.
            proficiency_map: Optional dict mapping skill name to proficiency level.

        Returns:
            SkillGapReport with matched/missing skills and learning suggestions.
        """
        if self._llm:
            try:
                return self._analyze_llm(
                    candidate_skills,
                    job_description,
                    candidate_resume,
                    proficiency_map,
                )
            except Exception as e:
                logger.warning("LLM skill gap analysis failed: %s", e)

        return self._analyze_rule_based(
            candidate_skills,
            job_description,
            candidate_resume,
            proficiency_map,
        )

    def _analyze_llm(
        self,
        candidate_skills: List[str],
        job_description: str,
        candidate_resume: str,
        proficiency_map: Optional[Dict[str, str]],
    ) -> SkillGapReport:
        prof_text = ""
        if proficiency_map:
            prof_text = "\nProficiency levels: " + ", ".join(f"{k} ({v})" for k, v in proficiency_map.items())

        prompt = (
            "Analyze the skill gap between a candidate and a job posting.\n\n"
            f"Candidate Skills: {', '.join(candidate_skills)}\n"
            f"{prof_text}\n\n"
            f"Job Description:\n{job_description[:3000]}\n\n"
            f"Resume:\n{candidate_resume[:2000] if candidate_resume else 'N/A'}\n\n"
            "Return JSON with:\n"
            "- matched_skills: [{skill, category, proficiency, in_resume}]\n"
            "- missing_skills: [{skill, category, importance: critical/high/medium}]\n"
            "- partial_matches: [{candidate_skill, job_skill, similarity}]\n"
            "- learning_suggestions: [{skill, type: course|certification|practice, name, url, priority, estimated_time}]\n"
            "- overall_match_pct: number\n"
            "- critical_gaps: [str]"
        )
        import json

        response = self._llm.generate(prompt, temperature=0.2, max_tokens=2000)
        data = json.loads(response)

        matched = [SkillMatch(**m) for m in data.get("matched_skills", [])]
        missing = [SkillMatch(**m, matched=False) for m in data.get("missing_skills", [])]

        return SkillGapReport(
            matched_skills=matched,
            missing_skills=missing,
            partial_matches=data.get("partial_matches", []),
            learning_suggestions=data.get("learning_suggestions", []),
            overall_match_pct=data.get("overall_match_pct", 0),
            critical_gaps=data.get("critical_gaps", []),
            source="ai",
        )

    def _analyze_rule_based(
        self,
        candidate_skills: List[str],
        job_description: str,
        candidate_resume: str,
        proficiency_map: Optional[Dict[str, str]],
    ) -> SkillGapReport:
        # Extract skills from job description
        job_skills = self._extract_skills_from_jd(job_description)
        candidate_lower = {s.lower().strip() for s in candidate_skills}
        resume_lower = candidate_resume.lower() if candidate_resume else ""

        matched = []
        missing = []
        partial = []

        for job_skill in job_skills:
            skill_lower = job_skill.lower().strip()
            category = self._categorize_skill(skill_lower)

            # Exact match
            if skill_lower in candidate_lower or any(re.search(r'(?<!\w)' + re.escape(skill_lower) + r'(?!\w)', c) for c in candidate_lower):
                prof = proficiency_map.get(skill_lower, "") if proficiency_map else ""
                in_resume = skill_lower in resume_lower
                matched.append(
                    SkillMatch(
                        skill=job_skill,
                        matched=True,
                        category=category,
                        proficiency=prof,
                        in_resume=in_resume,
                    )
                )
                continue

            # Partial / fuzzy match
            best_match = None
            best_sim = 0.0
            for cand_skill in candidate_lower:
                sim = self._skill_similarity(skill_lower, cand_skill)
                if sim > best_sim:
                    best_sim = sim
                    best_match = cand_skill

            if best_sim >= 0.6:
                partial.append(
                    {
                        "candidate_skill": best_match,
                        "job_skill": job_skill,
                        "similarity": round(best_sim, 2),
                    }
                )
                prof = proficiency_map.get(best_match or "", "") if proficiency_map else ""
                matched.append(
                    SkillMatch(
                        skill=job_skill,
                        matched=True,
                        category=category,
                        proficiency=prof,
                        in_resume=best_match is not None and best_match in resume_lower,
                    )
                )
            else:
                missing.append(
                    SkillMatch(
                        skill=job_skill,
                        matched=False,
                        category=category,
                    )
                )

        # Compute match percentage
        total = len(job_skills)
        match_pct = (len(matched) / total * 100) if total > 0 else 0

        # Identify critical gaps
        critical = [m.skill for m in missing if m.category in ("language", "framework")]

        # Generate learning suggestions
        suggestions = []
        for m in missing[:5]:
            resource = _LEARNING_RESOURCES.get(m.skill.lower())
            if resource:
                suggestions.append(
                    {
                        "skill": m.skill,
                        "type": resource["type"],
                        "name": resource["name"],
                        "url": resource["url"],
                        "priority": "high" if m.category in ("language", "framework") else "medium",
                        "estimated_time": self._estimate_learning_time(m.skill),
                    }
                )
            else:
                suggestions.append(
                    {
                        "skill": m.skill,
                        "type": "self-study",
                        "name": f"Learn {m.skill}",
                        "url": "",
                        "priority": "medium",
                        "estimated_time": self._estimate_learning_time(m.skill),
                    }
                )

        return SkillGapReport(
            matched_skills=matched,
            missing_skills=missing,
            partial_matches=partial,
            learning_suggestions=suggestions,
            overall_match_pct=round(match_pct, 1),
            critical_gaps=critical,
            source="fallback",
        )

    def _extract_skills_from_jd(self, jd: str) -> List[str]:
        skills = []
        text_lower = jd.lower()

        # Check all taxonomy categories
        for category, skill_list in _SKILL_CATEGORIES.items():
            for skill in skill_list:
                if re.search(r'(?<!\w)' + re.escape(skill) + r'(?!\w)', text_lower):
                    skills.append(skill)

        # Also extract capitalized terms that look like technologies
        tech_terms = re.findall(r"\b([A-Z][a-zA-Z#+.]{2,15})\b", jd)
        for term in tech_terms:
            if term.lower() not in {s.lower() for s in skills}:
                # Only add if it looks like a tech name
                if any(c.isdigit() or c in "+#." for c in term):
                    skills.append(term)

        return list(dict.fromkeys(skills))  # deduplicate preserving order

    def _categorize_skill(self, skill: str) -> str:
        for category, skill_list in _SKILL_CATEGORIES.items():
            if skill in skill_list:
                return category
        return "domain"

    def _skill_similarity(self, a: str, b: str) -> float:
        if a == b:
            return 1.0
        if a in b or b in a:
            return 0.8

        # Simple character overlap ratio
        set_a = set(a)
        set_b = set(b)
        intersection = set_a & set_b
        union = set_a | set_b
        return len(intersection) / len(union) if union else 0.0

    def _estimate_learning_time(self, skill: str) -> str:
        complex_skills = {"kubernetes", "terraform", "rust", "scala", "go"}
        medium_skills = {"react", "angular", "django", "fastapi", "pytorch", "tensorflow"}

        if skill.lower() in complex_skills:
            return "4-8 weeks"
        elif skill.lower() in medium_skills:
            return "2-4 weeks"
        else:
            return "1-2 weeks"
