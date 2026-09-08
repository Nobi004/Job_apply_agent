"""Market Intelligence Module.

Aggregates scraped job data to compute market-level insights:
skill demand trends, salary distributions, remote ratios, hiring velocity.
"""

from __future__ import annotations

import logging
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


@dataclass
class SkillDemand:
    skill: str
    count: int
    percentage: float
    trend: str = "stable"  # rising, falling, stable, emerging


@dataclass
class SalaryDistribution:
    role: str
    location: str
    min_salary: int = 0
    max_salary: int = 0
    median: int = 0
    sample_size: int = 0


@dataclass
class CompanyHiring:
    company: str
    job_count: int
    avg_salary_min: int = 0
    avg_salary_max: int = 0
    remote_pct: float = 0.0


@dataclass
class MarketReport:
    total_jobs: int = 0
    skill_demand: List[SkillDemand] = field(default_factory=list)
    salary_distribution: List[SalaryDistribution] = field(default_factory=list)
    remote_percentage: float = 0.0
    visa_sponsorship_pct: float = 0.0
    top_companies: List[CompanyHiring] = field(default_factory=list)
    source_breakdown: Dict[str, int] = field(default_factory=dict)
    location_breakdown: Dict[str, int] = field(default_factory=dict)
    source: str = "fallback"

    def to_dict(self) -> dict:
        return {
            "total_jobs": self.total_jobs,
            "skill_demand": [
                {"skill": s.skill, "count": s.count, "percentage": s.percentage, "trend": s.trend}
                for s in self.skill_demand
            ],
            "salary_distribution": [
                {
                    "role": s.role,
                    "location": s.location,
                    "min": s.min_salary,
                    "max": s.max_salary,
                    "median": s.median,
                    "sample_size": s.sample_size,
                }
                for s in self.salary_distribution
            ],
            "remote_percentage": self.remote_percentage,
            "visa_sponsorship_pct": self.visa_sponsorship_pct,
            "top_companies": [
                {
                    "company": c.company,
                    "job_count": c.job_count,
                    "avg_salary_min": c.avg_salary_min,
                    "avg_salary_max": c.avg_salary_max,
                    "remote_pct": c.remote_pct,
                }
                for c in self.top_companies
            ],
            "source_breakdown": self.source_breakdown,
            "location_breakdown": self.location_breakdown,
            "source": self.source,
        }


class MarketIntelligence:
    """Aggregate job data for market-level insights."""

    def __init__(self, llm_client=None):
        self._llm = llm_client

    def analyze(self, jobs: List[Dict], days: int = 30) -> MarketReport:
        """Analyze market from a list of job dicts.

        Args:
            jobs: List of job dicts with keys: title, description, salary_min,
                  salary_max, location, remote, source, company_name, skills, etc.
            days: Analysis window in days.

        Returns:
            MarketReport with market-level insights.
        """
        if not jobs:
            return MarketReport(source="fallback")

        if self._llm:
            try:
                return self._analyze_llm(jobs)
            except Exception as e:
                logger.warning("LLM market analysis failed: %s", e)

        return self._analyze_rule_based(jobs)

    def _analyze_llm(self, jobs: List[Dict]) -> MarketReport:
        jobs_summary = []
        for j in jobs[:50]:
            jobs_summary.append(
                {
                    "title": j.get("title", ""),
                    "company": j.get("company_name", ""),
                    "salary": f"{j.get('salary_min', '')}-{j.get('salary_max', '')}",
                    "remote": j.get("remote", False),
                    "skills": j.get("skills", []),
                }
            )

        import json

        prompt = (
            "Analyze this job market data and provide insights.\n\n"
            f"Jobs ({len(jobs)} total):\n{json.dumps(jobs_summary[:30], indent=2)}\n\n"
            "Return JSON with:\n"
            "- skill_demand: [{skill, count, percentage, trend: rising/falling/stable}]\n"
            "- remote_percentage: number\n"
            "- visa_sponsorship_pct: number\n"
            "- top_companies: [{company, job_count}]"
        )
        response = self._llm.generate(prompt, temperature=0.3, max_tokens=2000)
        data = json.loads(response)

        report = MarketReport(
            total_jobs=len(jobs),
            remote_percentage=data.get("remote_percentage", 0),
            visa_sponsorship_pct=data.get("visa_sponsorship_pct", 0),
            source="ai",
        )
        for sd in data.get("skill_demand", []):
            report.skill_demand.append(SkillDemand(**sd))
        for c in data.get("top_companies", []):
            report.top_companies.append(CompanyHiring(**c))
        return report

    def _analyze_rule_based(self, jobs: List[Dict]) -> MarketReport:
        report = MarketReport(total_jobs=len(jobs), source="fallback")

        # Skill demand
        skill_counter: Counter[str] = Counter()
        for j in jobs:
            skills = j.get("skills", [])
            if isinstance(skills, str):
                skills = [s.strip() for s in skills.split(",")]
            for s in skills:
                skill_counter[s.lower().strip()] += 1

        total = len(jobs) or 1
        for skill, count in skill_counter.most_common(20):
            report.skill_demand.append(
                SkillDemand(
                    skill=skill,
                    count=count,
                    percentage=round(count / total * 100, 1),
                )
            )

        # Remote percentage
        remote_count = sum(1 for j in jobs if j.get("remote"))
        report.remote_percentage = round(remote_count / total * 100, 1)

        # Visa sponsorship
        visa_count = sum(1 for j in jobs if j.get("visa_sponsorship"))
        report.visa_sponsorship_pct = round(visa_count / total * 100, 1)

        # Salary distribution
        salary_jobs = [j for j in jobs if j.get("salary_min") or j.get("salary_max")]
        if salary_jobs:
            by_role = defaultdict(list)
            for j in salary_jobs:
                title = j.get("title", "unknown")
                by_role[title].append(j)

            for role, role_jobs in list(by_role.items())[:5]:
                mins = [j["salary_min"] for j in role_jobs if j.get("salary_min")]
                maxs = [j["salary_max"] for j in role_jobs if j.get("salary_max")]
                if mins or maxs:
                    report.salary_distribution.append(
                        SalaryDistribution(
                            role=role,
                            location=role_jobs[0].get("location", ""),
                            min_salary=int(min(mins)) if mins else 0,
                            max_salary=int(max(maxs)) if maxs else 0,
                            median=int((sum(mins) + sum(maxs)) / (len(mins) + len(maxs))) if mins or maxs else 0,
                            sample_size=len(role_jobs),
                        )
                    )

        # Company hiring velocity
        company_counter: Counter[str] = Counter()
        company_salaries: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"min": [], "max": [], "remote": 0})
        for j in jobs:
            company = j.get("company_name", "unknown")
            company_counter[company] += 1
            if j.get("salary_min"):
                company_salaries[company]["min"].append(j["salary_min"])
            if j.get("salary_max"):
                company_salaries[company]["max"].append(j["salary_max"])
            if j.get("remote"):
                company_salaries[company]["remote"] += 1

        for company, count in company_counter.most_common(10):
            sal = company_salaries[company]
            report.top_companies.append(
                CompanyHiring(
                    company=company,
                    job_count=count,
                    avg_salary_min=int(sum(sal["min"]) / len(sal["min"])) if sal["min"] else 0,
                    avg_salary_max=int(sum(sal["max"]) / len(sal["max"])) if sal["max"] else 0,
                    remote_pct=round(sal["remote"] / count * 100, 1) if count > 0 else 0,
                )
            )

        # Source breakdown
        source_counter = Counter(j.get("source", "unknown") for j in jobs)
        report.source_breakdown = dict(source_counter.most_common(10))

        # Location breakdown
        location_counter = Counter(j.get("location", "unknown") for j in jobs)
        report.location_breakdown = dict(location_counter.most_common(10))

        return report
