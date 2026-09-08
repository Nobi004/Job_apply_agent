"""Profile-aware scorer wrapper.

Translates database models into the dict format expected by JobFitScorer,
then augments results with match explanations and skill gap analysis.
"""

from __future__ import annotations

import re
from typing import Any, Dict

from .explainer import JobExplainer
from .fit_scorer import JobFitScorer


def _build_profile_dict(profile, preferences) -> Dict[str, Any]:
    """Translate CandidateProfile + CareerPreference into the dict
    that JobFitScorer.__init__ expects."""
    return {
        "title": getattr(profile, "title", "") or "",
        "years_experience": getattr(profile, "years_experience", 0) or 0,
        "requires_sponsorship": getattr(profile, "requires_sponsorship", False) or False,
        "location": getattr(profile, "location", "") or "",
        "summary": getattr(profile, "summary", "") or "",
        "preferred_roles": getattr(preferences, "preferred_roles", "") if preferences else "",
        "preferred_locations": getattr(preferences, "preferred_locations", "") if preferences else "",
        "remote_only": getattr(preferences, "remote_only", False) if preferences else False,
        "min_salary": getattr(preferences, "min_salary", None) if preferences else None,
        "salary_currency": getattr(preferences, "salary_currency", "USD") if preferences else "USD",
    }


def _tokenize(text: str) -> set[str]:
    """Lowercase tokenize for skill matching."""
    if not text:
        return set()
    return set(re.findall(r"[a-zA-Z][a-zA-Z+#/. ]{1,30}", text.lower()))


class PersonalizedScorer:
    """Wraps JobFitScorer + JobExplainer to work with DB models directly."""

    def __init__(self, profile, skills, preferences):
        self._profile = profile
        self._skills = skills or []
        self._preferences = preferences
        self._candidate_dict = _build_profile_dict(profile, preferences)
        self._skill_names = [s.name for s in self._skills if s.name]
        self._scorer = JobFitScorer(self._candidate_dict, self._skill_names)
        self._explainer = JobExplainer()

    def score_job(self, job: Dict) -> Dict:
        """Score a single job and return the job dict augmented with:
        - match_score
        - fit_breakdown
        - explanation
        - skill_matches
        - skill_gaps
        """
        fit = self._scorer.score(job)

        skill_matches, skill_gaps = self._extract_skill_gaps(job)

        explanation = self._explainer.explain(job, fit)

        return {
            **job,
            "match_score": round(fit.total, 1),
            "fit_breakdown": fit.to_dict(),
            "explanation": explanation,
            "skill_matches": skill_matches,
            "skill_gaps": skill_gaps,
        }

    def _extract_skill_gaps(self, job: Dict) -> tuple[list[str], list[str]]:
        """Compare job requirements against candidate skills."""
        job_text = " ".join(
            [
                job.get("title", ""),
                job.get("description", ""),
                " ".join(job.get("tags", []) if isinstance(job.get("tags"), list) else []),
            ]
        )
        job_tokens = _tokenize(job_text)

        candidate_skills_lower = {s.name.lower(): s.name for s in self._skills}

        matched = []
        gaps: list[str] = []

        for skill_lower, skill_name in candidate_skills_lower.items():
            if skill_lower in job_tokens or any(skill_lower in token for token in job_tokens):
                matched.append(skill_name)

        for token in job_tokens:
            if len(token) < 3:
                continue
            is_skill = any(token in sn.lower() or sn.lower() in token for sn in candidate_skills_lower)
            if not is_skill and token not in {
                "the",
                "and",
                "for",
                "with",
                "this",
                "that",
                "from",
                "our",
                "your",
                "will",
                "can",
                "are",
                "has",
                "have",
                "you",
                "we",
                "team",
                "work",
                "experience",
                "years",
                "job",
                "role",
            }:
                if token not in [g.lower() for g in gaps]:
                    gaps.append(token)

        return matched, gaps[:10]
