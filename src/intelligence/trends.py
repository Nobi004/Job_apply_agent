"""Skill Trend Analysis.

Tracks skill demand over time, identifies emerging/declining skills,
and generates trend reports with LLM analysis.
"""

from __future__ import annotations

import logging
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class SkillTrendPoint:
    skill: str
    period: str
    job_count: int
    growth_pct: float  # % change vs previous period
    source: str = ""


@dataclass
class SkillTrendReport:
    current_demand: List[SkillTrendPoint] = field(default_factory=list)
    rising_skills: List[str] = field(default_factory=list)
    declining_skills: List[str] = field(default_factory=list)
    emerging_skills: List[str] = field(default_factory=list)
    top_10: List[Dict[str, Any]] = field(default_factory=list)
    trend_summary: str = ""
    source: str = "fallback"

    def to_dict(self) -> dict:
        return {
            "current_demand": [
                {
                    "skill": p.skill,
                    "period": p.period,
                    "job_count": p.job_count,
                    "growth_pct": p.growth_pct,
                    "source": p.source,
                }
                for p in self.current_demand
            ],
            "rising_skills": self.rising_skills,
            "declining_skills": self.declining_skills,
            "emerging_skills": self.emerging_skills,
            "top_10": self.top_10,
            "trend_summary": self.trend_summary,
            "source": self.source,
        }


class SkillTrends:
    """Analyze skill demand trends from job data."""

    def __init__(self, llm_client=None):
        self._llm = llm_client

    def analyze(
        self,
        jobs: List[Dict],
        previous_jobs: Optional[List[Dict]] = None,
        timeframe_months: int = 6,
    ) -> SkillTrendReport:
        """Analyze skill trends by comparing current vs historical job data.

        Args:
            jobs: Current period job postings.
            previous_jobs: Previous period job postings (for trend calculation).
            timeframe_months: Analysis window.

        Returns:
            SkillTrendReport with trend analysis.
        """
        if not jobs:
            return SkillTrendReport(source="fallback")

        if self._llm:
            try:
                return self._analyze_llm(jobs, previous_jobs, timeframe_months)
            except Exception as e:
                logger.warning("LLM trend analysis failed: %s", e)

        return self._analyze_rule_based(jobs, previous_jobs, timeframe_months)

    def _analyze_llm(
        self,
        jobs: List[Dict],
        previous_jobs: Optional[List[Dict]],
        timeframe_months: int,
    ) -> SkillTrendReport:
        import json

        # Summarize current skills
        current_skills: Counter[str] = Counter()
        for j in jobs:
            for s in j.get("skills", []):
                current_skills[s.lower().strip()] += 1

        previous_skills: Counter[str] = Counter()
        if previous_jobs:
            for j in previous_jobs:
                for s in j.get("skills", []):
                    previous_skills[s.lower().strip()] += 1

        prompt = (
            f"Analyze skill demand trends for AI/ML engineering jobs.\n\n"
            f"Current period ({len(jobs)} jobs): {json.dumps(dict(current_skills.most_common(30)))}\n"
            f"Previous period ({len(previous_jobs or [])} jobs): {json.dumps(dict(previous_skills.most_common(30)))}\n\n"
            "Return JSON with:\n"
            "- rising_skills: top 5 skills with increasing demand\n"
            "- declining_skills: top 3 skills with decreasing demand\n"
            "- emerging_skills: top 3 new/emerging skills\n"
            "- trend_summary: 2-3 sentence market trend summary"
        )
        response = self._llm.generate(prompt, temperature=0.3, max_tokens=1500)
        data = json.loads(response)

        report = SkillTrendReport(
            rising_skills=data.get("rising_skills", []),
            declining_skills=data.get("declining_skills", []),
            emerging_skills=data.get("emerging_skills", []),
            trend_summary=data.get("trend_summary", ""),
            source="ai",
        )

        for skill, count in current_skills.most_common(10):
            prev_count = previous_skills.get(skill, 0) if previous_skills else 0
            growth = 0.0
            if prev_count > 0:
                growth = round((count - prev_count) / prev_count * 100, 1)
            elif previous_jobs is not None:
                growth = 100.0  # New skill
            report.current_demand.append(
                SkillTrendPoint(skill=skill, period="current", job_count=count, growth_pct=growth)
            )
            report.top_10.append({"skill": skill, "demand": count, "growth": growth})

        return report

    def _analyze_rule_based(
        self,
        jobs: List[Dict],
        previous_jobs: Optional[List[Dict]],
        timeframe_months: int,
    ) -> SkillTrendReport:
        report = SkillTrendReport(source="fallback")

        # Count current skills
        current: Counter[str] = Counter()
        for j in jobs:
            for s in j.get("skills", []):
                current[s.lower().strip()] += 1

        # Count previous skills
        previous: Counter[str] = Counter()
        if previous_jobs:
            for j in previous_jobs:
                for s in j.get("skills", []):
                    previous[s.lower().strip()] += 1

        # Build demand points
        for skill, count in current.most_common(20):
            prev_count = previous.get(skill, 0) if previous else 0
            growth = 0.0
            if prev_count > 0:
                growth = round((count - prev_count) / prev_count * 100, 1)
            elif previous_jobs is not None:
                growth = 100.0

            report.current_demand.append(
                SkillTrendPoint(skill=skill, period="current", job_count=count, growth_pct=growth)
            )
            report.top_10.append({"skill": skill, "demand": count, "growth": growth})
            if len(report.top_10) >= 10:
                break

        # Identify trends
        if previous:
            current_set = set(current.keys())
            previous_set = set(previous.keys())

            rising = []
            declining = []
            for skill in current_set & previous_set:
                growth = (current[skill] - previous[skill]) / max(previous[skill], 1) * 100
                if growth > 20:
                    rising.append(skill)
                elif growth < -20:
                    declining.append(skill)

            report.rising_skills = sorted(rising, key=lambda s: current[s] - previous.get(s, 0), reverse=True)[:5]
            report.declining_skills = sorted(declining, key=lambda s: previous.get(s, 0) - current[s], reverse=True)[:3]

            emerging = current_set - previous_set
            report.emerging_skills = sorted(emerging, key=lambda s: current[s], reverse=True)[:3]
        else:
            # No previous data — top skills are "rising"
            report.rising_skills = [s for s, _ in current.most_common(5)]

        # Summary
        top = [f"{s} ({c} jobs)" for s, c in current.most_common(3)]
        report.trend_summary = (
            f"Top in-demand skills: {', '.join(top)}. "
            f"{len(report.rising_skills)} rising, {len(report.declining_skills)} declining, "
            f"{len(report.emerging_skills)} emerging."
        )

        return report
