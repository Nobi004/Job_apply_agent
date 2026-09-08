"""AI-powered Resume Optimizer.

Generates prioritized optimization suggestions based on ATS scan results
and job description requirements.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .ats_scanner import ATSScanResult

logger = logging.getLogger(__name__)


@dataclass
class OptimizationItem:
    field: str  # section, keyword, formatting, content, experience
    current: str
    suggested: str
    impact_score: int  # expected score improvement (0-20)
    priority: str  # critical, high, medium, low
    rationale: str = ""


@dataclass
class OptimizationPlan:
    items: List[OptimizationItem] = field(default_factory=list)
    estimated_score_improvement: int = 0
    current_score: int = 0
    target_score: int = 0
    source: str = "fallback"

    def to_dict(self) -> dict:
        return {
            "items": [
                {
                    "field": i.field,
                    "current": i.current,
                    "suggested": i.suggested,
                    "impact_score": i.impact_score,
                    "priority": i.priority,
                    "rationale": i.rationale,
                }
                for i in self.items
            ],
            "estimated_score_improvement": self.estimated_score_improvement,
            "current_score": self.current_score,
            "target_score": self.target_score,
            "source": self.source,
        }


class ResumeOptimizer:
    """Generate resume optimization plans from ATS scan results."""

    def __init__(self, llm_client=None):
        self._llm = llm_client

    def optimize(
        self,
        scan_result: ATSScanResult,
        job_description: str = "",
        candidate_profile: Optional[Dict] = None,
    ) -> OptimizationPlan:
        """Generate an optimization plan based on scan results.

        Args:
            scan_result: Result from ATSScanner.scan()
            job_description: Target job description for keyword optimization.
            candidate_profile: Candidate info for personalization.

        Returns:
            OptimizationPlan with prioritized changes.
        """
        if self._llm:
            try:
                return self._optimize_llm(scan_result, job_description, candidate_profile)
            except Exception as e:
                logger.warning("LLM optimization failed, using fallback: %s", e)

        return self._optimize_rule_based(scan_result, job_description)

    def _optimize_llm(
        self,
        scan_result: ATSScanResult,
        job_description: str,
        candidate_profile: Optional[Dict],
    ) -> OptimizationPlan:
        profile_text = ""
        if candidate_profile:
            profile_text = (
                f"Candidate: {candidate_profile.get('name', '')}\n"
                f"Title: {candidate_profile.get('title', '')}\n"
                f"Skills: {', '.join(candidate_profile.get('skills', []))}\n"
            )

        prompt = (
            "Given this ATS scan result, generate a prioritized resume optimization plan.\n\n"
            f"ATS Scan Result:\n"
            f"- Overall Score: {scan_result.overall_score}/100\n"
            f"- ATS Compatibility: {scan_result.ats_compatibility}/100\n"
            f"- Sections Found: {', '.join(scan_result.sections_found)}\n"
            f"- Sections Missing: {', '.join(scan_result.sections_missing)}\n"
            f"- Keyword Matches: {scan_result.keyword_matches}\n"
            f"- Keyword Gaps: {', '.join(scan_result.keyword_gaps[:10])}\n"
            f"- Formatting Issues: {', '.join(scan_result.formatting_issues)}\n"
            f"- Content Issues: {', '.join(scan_result.content_issues)}\n\n"
            f"Job Description:\n{job_description[:2000] if job_description else 'N/A'}\n\n"
            f"{profile_text}\n"
            'Return JSON: {"items": [{"field": str, "current": str, "suggested": str, '
            '"impact_score": int 0-20, "priority": "critical|high|medium|low", '
            '"rationale": str}], "estimated_score_improvement": int}'
        )
        import json

        response = self._llm.generate(prompt, temperature=0.2, max_tokens=2000)
        data = json.loads(response)

        items = [OptimizationItem(**item) for item in data.get("items", [])]
        improvement = data.get("estimated_score_improvement", 0)
        target = min(100, scan_result.overall_score + improvement)

        return OptimizationPlan(
            items=items,
            estimated_score_improvement=improvement,
            current_score=scan_result.overall_score,
            target_score=target,
            source="ai",
        )

    def _optimize_rule_based(
        self,
        scan_result: ATSScanResult,
        job_description: str,
    ) -> OptimizationPlan:
        items = []

        # 1. Missing sections (highest impact)
        for section in scan_result.sections_missing:
            priority = "critical" if section in ("experience", "skills") else "high"
            items.append(
                OptimizationItem(
                    field="section",
                    current=f"Missing {section} section",
                    suggested=f"Add a {section} section with relevant content",
                    impact_score=15 if section in ("experience", "skills") else 10,
                    priority=priority,
                    rationale=f"ATS systems specifically look for {section} sections",
                )
            )

        # 2. Keyword gaps (high impact)
        for keyword in scan_result.keyword_gaps[:8]:
            items.append(
                OptimizationItem(
                    field="keyword",
                    current=f"Missing keyword: {keyword}",
                    suggested=f"Incorporate '{keyword}' naturally into experience or skills",
                    impact_score=5,
                    priority="high",
                    rationale=f"Job description requires {keyword} but it's not in your resume",
                )
            )

        # 3. Formatting issues
        for issue in scan_result.formatting_issues:
            priority = "high" if "tab" in issue.lower() else "medium"
            items.append(
                OptimizationItem(
                    field="formatting",
                    current=issue,
                    suggested=issue.replace("Contains", "Remove").replace("— use spaces instead", ""),
                    impact_score=5,
                    priority=priority,
                    rationale="Formatting issues can cause ATS parsing failures",
                )
            )

        # 4. Content issues
        for issue in scan_result.content_issues:
            priority = "high" if "email" in issue.lower() else "medium"
            suggestion = issue
            if "email" in issue.lower():
                suggestion = "Add professional email address at top of resume"
            elif "action verb" in issue.lower():
                suggestion = "Replace passive descriptions with action verbs (Built, Led, Designed...)"
            elif "skills section" in issue.lower():
                suggestion = "Add a dedicated Skills section listing technical proficiencies"

            items.append(
                OptimizationItem(
                    field="content",
                    current=issue,
                    suggested=suggestion,
                    impact_score=8 if "email" in issue.lower() else 5,
                    priority=priority,
                    rationale=issue,
                )
            )

        # 5. Score-specific recommendations
        if scan_result.overall_score < 50:
            items.append(
                OptimizationItem(
                    field="overall",
                    current=f"Score is {scan_result.overall_score}/100",
                    suggested="Major revision needed — consider rewriting resume from scratch with this job in mind",
                    impact_score=20,
                    priority="critical",
                    rationale="Very low ATS score indicates fundamental alignment issues",
                )
            )
        elif scan_result.overall_score < 70:
            items.append(
                OptimizationItem(
                    field="overall",
                    current=f"Score is {scan_result.overall_score}/100",
                    suggested="Moderate improvements needed — focus on keyword alignment and section completeness",
                    impact_score=10,
                    priority="high",
                    rationale="Below-average score with room for improvement",
                )
            )

        # Sort by priority and impact
        priority_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        items.sort(key=lambda x: (priority_order.get(x.priority, 9), -x.impact_score))

        total_impact = sum(i.impact_score for i in items)
        target = min(100, scan_result.overall_score + total_impact)

        return OptimizationPlan(
            items=items,
            estimated_score_improvement=min(40, total_impact),  # Cap at 40 points
            current_score=scan_result.overall_score,
            target_score=target,
            source="fallback",
        )
