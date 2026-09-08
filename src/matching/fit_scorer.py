"""Job Intelligence Engine — structured job-candidate fit scoring.

Replaces the simplistic keyword scorer with a multi-factor weighted system.
Each factor produces a 0-100 sub-score, weighted to produce a final fit score.
"""

from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class FitBreakdown:
    """Detailed breakdown of job fit scoring."""

    role_fit: float = 0.0
    skill_fit: float = 0.0
    experience_fit: float = 0.0
    seniority_fit: float = 0.0
    location_fit: float = 0.0
    compensation_fit: float = 0.0
    domain_fit: float = 0.0
    company_fit: float = 0.0
    sponsorship_fit: float = 0.0
    career_growth: float = 0.0
    total: float = 0.0
    strengths: List[str] = field(default_factory=list)
    risks: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict:
        return {
            "role_fit": round(self.role_fit, 1),
            "skill_fit": round(self.skill_fit, 1),
            "experience_fit": round(self.experience_fit, 1),
            "seniority_fit": round(self.seniority_fit, 1),
            "location_fit": round(self.location_fit, 1),
            "compensation_fit": round(self.compensation_fit, 1),
            "domain_fit": round(self.domain_fit, 1),
            "company_fit": round(self.company_fit, 1),
            "sponsorship_fit": round(self.sponsorship_fit, 1),
            "career_growth": round(self.career_growth, 1),
            "total": round(self.total, 1),
            "strengths": self.strengths,
            "risks": self.risks,
        }


# Weight configuration
WEIGHTS = {
    "role_fit": 0.20,
    "skill_fit": 0.20,
    "experience_fit": 0.15,
    "seniority_fit": 0.10,
    "location_fit": 0.08,
    "compensation_fit": 0.07,
    "domain_fit": 0.05,
    "company_fit": 0.05,
    "sponsorship_fit": 0.05,
    "career_growth": 0.05,
}

# Role keyword groups
ROLE_GROUPS = {
    "ai_engineer": [
        "ai engineer",
        "artificial intelligence",
        "machine learning engineer",
        "ml engineer",
        "deep learning",
        "neural network",
    ],
    "llm_engineer": [
        "llm engineer",
        "llm",
        "large language model",
        "gen ai",
        "generative ai",
        "nlp engineer",
        "natural language",
    ],
    "data_scientist": [
        "data scientist",
        "data analyst",
        "analytics",
        "statistical",
    ],
    "ml_researcher": [
        "research engineer",
        "research scientist",
        "ml researcher",
        "machine learning researcher",
    ],
    "cv_engineer": [
        "computer vision",
        "cv engineer",
        "image processing",
        "object detection",
    ],
    "mlops": [
        "mlops",
        "ml platform",
        "ml infrastructure",
        "ml engineer",
        "machine learning platform",
    ],
    "backend": [
        "backend engineer",
        "software engineer",
        "full stack",
        "fullstack",
        "server side",
        "api engineer",
    ],
}

# Seniority mapping
SENIORITY_LEVELS = {
    "junior": 1,
    "entry": 1,
    "mid": 2,
    "intermediate": 2,
    "senior": 3,
    "lead": 4,
    "staff": 5,
    "principal": 6,
    "director": 7,
}


class JobFitScorer:
    """Multi-factor job-candidate fit scorer."""

    def __init__(self, candidate_profile: Dict, candidate_skills: List[str]):
        """
        Args:
            candidate_profile: Dict with keys like title, years_experience,
                               requires_sponsorship, location, etc.
            candidate_skills: List of lowercase skill names.
        """
        self.profile = candidate_profile
        self.skills = [s.lower() for s in candidate_skills]

    def score(self, job: Dict) -> FitBreakdown:
        """Score a job against the candidate profile."""
        breakdown = FitBreakdown()

        breakdown.role_fit = self._score_role_fit(job)
        breakdown.skill_fit = self._score_skill_fit(job)
        breakdown.experience_fit = self._score_experience_fit(job)
        breakdown.seniority_fit = self._score_seniority_fit(job)
        breakdown.location_fit = self._score_location_fit(job)
        breakdown.compensation_fit = self._score_compensation_fit(job)
        breakdown.domain_fit = self._score_domain_fit(job)
        breakdown.company_fit = self._score_company_fit(job)
        breakdown.sponsorship_fit = self._score_sponsorship_fit(job)
        breakdown.career_growth = self._score_career_growth(job)

        # Calculate weighted total
        breakdown.total = (
            breakdown.role_fit * WEIGHTS["role_fit"]
            + breakdown.skill_fit * WEIGHTS["skill_fit"]
            + breakdown.experience_fit * WEIGHTS["experience_fit"]
            + breakdown.seniority_fit * WEIGHTS["seniority_fit"]
            + breakdown.location_fit * WEIGHTS["location_fit"]
            + breakdown.compensation_fit * WEIGHTS["compensation_fit"]
            + breakdown.domain_fit * WEIGHTS["domain_fit"]
            + breakdown.company_fit * WEIGHTS["company_fit"]
            + breakdown.sponsorship_fit * WEIGHTS["sponsorship_fit"]
            + breakdown.career_growth * WEIGHTS["career_growth"]
        )

        # Identify strengths and risks
        self._identify_strengths_risks(job, breakdown)

        return breakdown

    def _score_role_fit(self, job: Dict) -> float:
        """Score how well the job title matches candidate's target role."""
        job_title = job.get("title", "").lower()
        candidate_title = self.profile.get("title", "").lower()

        # Direct title match
        if job_title and candidate_title:
            # Extract core role keywords
            job_words = set(job_title.split())
            cand_words = set(candidate_title.split())
            overlap = job_words & cand_words
            if len(overlap) >= 2:
                return 95.0
            if len(overlap) == 1:
                return 75.0

        # Check role group matching
        for group_name, keywords in ROLE_GROUPS.items():
            for kw in keywords:
                if kw in job_title:
                    for cand_kw in candidate_title.split():
                        if cand_kw in kw or kw in cand_kw:
                            return 85.0

        # Check if any role keyword appears in job title
        all_role_kws = []
        for kws in ROLE_GROUPS.values():
            all_role_kws.extend(kws)

        for kw in all_role_kws:
            if kw in job_title:
                return 60.0

        return 30.0  # Low match

    def _score_skill_fit(self, job: Dict) -> float:
        """Score skill overlap between candidate and job requirements."""
        job_text = (f"{job.get('title', '')} {job.get('description', '')} {job.get('tags', '')}").lower()

        if not self.skills or not job_text:
            return 0.0

        matched = sum(1 for skill in self.skills if skill in job_text)
        ratio = matched / len(self.skills)

        # Bonus for matching core/primary skills
        return min(100.0, ratio * 120.0)

    def _score_experience_fit(self, job: Dict) -> float:
        """Score experience level fit."""
        min_years = job.get("min_experience_years")
        candidate_years = self.profile.get("years_experience")

        if min_years is None:
            return 80.0  # No requirement stated, assume OK
        if candidate_years is None:
            return 60.0  # Unknown, moderate score

        if candidate_years >= min_years:
            # Good fit — slight bonus for being over-qualified (up to a point)
            ratio = candidate_years / min_years
            if ratio <= 1.5:
                return 95.0
            elif ratio <= 2.0:
                return 85.0
            else:
                return 70.0  # Very overqualified
        else:
            # Underqualified
            deficit = min_years - candidate_years
            if deficit <= 1:
                return 70.0
            elif deficit <= 2:
                return 50.0
            else:
                return 25.0

    def _score_seniority_fit(self, job: Dict) -> float:
        """Score seniority level alignment."""
        job_seniority = job.get("seniority_level", "").lower()
        candidate_title = self.profile.get("title", "").lower()

        if not job_seniority:
            return 75.0  # Unknown, assume OK

        job_level = SENIORITY_LEVELS.get(job_seniority, 2)

        # Infer candidate level from title
        candidate_level = 2  # Default to mid
        for level_name, level_num in SENIORITY_LEVELS.items():
            if level_name in candidate_title:
                candidate_level = level_num
                break

        diff = abs(job_level - candidate_level)
        if diff == 0:
            return 95.0
        elif diff == 1:
            return 80.0
        elif diff == 2:
            return 55.0
        else:
            return 30.0

    def _score_location_fit(self, job: Dict) -> float:
        """Score location/remote compatibility."""
        if job.get("remote"):
            return 95.0

        job_location = (job.get("location", "") or "").lower()
        candidate_location = (self.profile.get("location", "") or "").lower()

        if not job_location:
            return 70.0

        # Check for remote indicators
        remote_keywords = ["remote", "anywhere", "worldwide", "distributed"]
        if any(kw in job_location for kw in remote_keywords):
            return 95.0

        # Check location match
        if candidate_location and job_location:
            # Simple substring match
            cand_parts = set(candidate_location.replace(",", " ").split())
            job_parts = set(job_location.replace(",", " ").split())
            if cand_parts & job_parts:
                return 90.0

        return 40.0  # Different location, not remote

    def _score_compensation_fit(self, job: Dict) -> float:
        """Score salary fit against preferences."""
        salary_min = job.get("salary_min")
        salary_max = job.get("salary_max")

        if salary_min is None and salary_max is None:
            return 70.0  # Unknown salary

        # Use midpoint if both available
        if salary_min and salary_max:
            avg_salary = (salary_min + salary_max) / 2
        elif salary_min:
            avg_salary = salary_min
        else:
            avg_salary = salary_max

        # For now, return moderate score if salary is listed
        if avg_salary > 0:
            return 80.0
        return 60.0

    def _score_domain_fit(self, job: Dict) -> float:
        """Score industry/domain fit."""
        job_desc = (job.get("description", "") or "").lower()
        candidate_summary = (self.profile.get("summary", "") or "").lower()

        # Check for domain keywords in both
        domain_keywords = [
            "ai",
            "machine learning",
            "nlp",
            "computer vision",
            "llm",
            "data science",
            "automation",
            "deep learning",
        ]

        job_domains = [kw for kw in domain_keywords if kw in job_desc]
        cand_domains = [kw for kw in domain_keywords if kw in candidate_summary]

        if not job_domains:
            return 60.0  # Can't determine domain

        overlap = set(job_domains) & set(cand_domains)
        if overlap:
            return min(100.0, 70.0 + len(overlap) * 10.0)

        return 40.0

    def _score_company_fit(self, job: Dict) -> float:
        """Score company fit based on available signals."""
        job_desc = (job.get("description", "") or "").lower()

        # Check for startup signals
        startup_signals = [
            "startup",
            "series a",
            "series b",
            "seed",
            "early stage",
            "funded",
        ]
        is_startup = any(sig in job_desc for sig in startup_signals)

        # Check candidate preference for startup
        candidate_title = (self.profile.get("title", "") or "").lower()
        prefers_startup = any(kw in candidate_title for kw in ["startup", "founder", "early"])

        if is_startup and prefers_startup:
            return 90.0
        elif is_startup or prefers_startup:
            return 70.0
        return 65.0

    def _score_sponsorship_fit(self, job: Dict) -> float:
        """Score visa sponsorship compatibility."""
        requires_sponsorship = self.profile.get("requires_sponsorship", False)

        if not requires_sponsorship:
            return 95.0  # No sponsorship needed

        # Check if job explicitly offers sponsorship
        job_desc = (job.get("description", "") or "").lower()
        job_tags = (job.get("tags", "") or "").lower()
        combined = f"{job_desc} {job_tags}"

        sponsorship_keywords = [
            "visa sponsorship",
            "sponsor visa",
            "h1b",
            "work permit",
            "international candidates",
            "visa sponsor",
        ]

        offers_sponsorship = any(kw in combined for kw in sponsorship_keywords)

        if offers_sponsorship:
            return 90.0
        return 30.0  # Assumes no sponsorship

    def _score_career_growth(self, job: Dict) -> float:
        """Score potential for career growth."""
        job_desc = (job.get("description", "") or "").lower()

        growth_signals = [
            "growth",
            "learning",
            "mentor",
            "career development",
            "promotion",
            "leadership",
            "scale",
            "greenfield",
            "build from scratch",
            "technical challenge",
        ]

        matches = sum(1 for sig in growth_signals if sig in job_desc)
        return min(100.0, 50.0 + matches * 10.0)

    def _identify_strengths_risks(self, job: Dict, breakdown: FitBreakdown) -> None:
        """Identify strengths and risks from the scoring."""
        job_desc = (job.get("description", "") or "").lower()

        # Strengths
        if breakdown.role_fit >= 80:
            breakdown.strengths.append("Strong role alignment")
        if breakdown.skill_fit >= 70:
            matched = [s for s in self.skills if s in job_desc]
            breakdown.strengths.append(f"Skills match: {', '.join(matched[:5])}")
        if breakdown.experience_fit >= 80:
            breakdown.strengths.append("Experience level fits well")
        if breakdown.location_fit >= 80:
            breakdown.strengths.append("Location/remote compatible")
        if breakdown.sponsorship_fit >= 80:
            breakdown.strengths.append("Work authorization aligned")

        # Risks
        if breakdown.role_fit < 50:
            breakdown.risks.append("Role may not align with career goals")
        if breakdown.skill_fit < 40:
            breakdown.risks.append("Low skill overlap with job requirements")
        if breakdown.experience_fit < 50:
            breakdown.risks.append("Experience level mismatch")
        if breakdown.seniority_fit < 50:
            breakdown.risks.append("Seniority level mismatch")
        if breakdown.sponsorship_fit < 50:
            breakdown.risks.append("Visa sponsorship may be required")
