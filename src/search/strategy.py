"""Personalized search strategy builder.

Transforms a user's profile, skills, preferences, and search settings
into a concrete SearchStrategy that the aggregator can execute.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List


# ── Synonym expansion map ─────────────────────────────────────────────

SYNONYM_MAP: dict[str, list[str]] = {
    "ai engineer": [
        "ml engineer",
        "machine learning engineer",
        "genai engineer",
        "artificial intelligence engineer",
    ],
    "ml engineer": [
        "ai engineer",
        "machine learning engineer",
        "data scientist",
    ],
    "machine learning engineer": [
        "ai engineer",
        "ml engineer",
    ],
    "llm engineer": [
        "ai engineer",
        "nlp engineer",
        "generative ai engineer",
    ],
    "generative ai engineer": [
        "llm engineer",
        "ai engineer",
    ],
    "data scientist": [
        "ml engineer",
        "machine learning engineer",
        "research scientist",
    ],
    "backend engineer": [
        "server side engineer",
        "api engineer",
        "software engineer",
    ],
    "full stack engineer": [
        "fullstack developer",
        "web engineer",
        "software engineer",
    ],
    "frontend engineer": [
        "front end developer",
        "ui engineer",
        "react developer",
    ],
    "devops engineer": [
        "sre",
        "platform engineer",
        "infrastructure engineer",
    ],
    "product manager": [
        "product owner",
        "program manager",
    ],
}


# ── Source mapping ─────────────────────────────────────────────────────

SOURCE_MAP: dict[str, str] = {
    "remoteok": "RemoteOKScraper",
    "remotive": "RemotiveScraper",
    "yc_was": "YCWASScraper",
    "yc": "YCWASScraper",
    "wellfound": "WellfoundScraper",
    "startup_jobs": "StartupJobsScraper",
    "linkedin": "LinkedInBDScraper",
    "facebook_groups": "FacebookGroupsScraper",
    "bdtechjobs": "BDTechJobsScraper",
}

REMOTE_SOURCES = {"remoteok", "remotive", "yc_was", "yc", "wellfound", "startup_jobs"}
BD_SOURCES = {"linkedin", "facebook_groups", "bdtechjobs"}


# ── Data class ─────────────────────────────────────────────────────────

@dataclass
class SearchStrategy:
    """Concrete search plan for one user."""
    keywords: List[str] = field(default_factory=list)
    locations: List[str] = field(default_factory=list)
    remote_only: bool = False
    sources: List[str] = field(default_factory=list)
    min_match_score: float = 70.0
    max_results: int = 10


# ── Helpers ────────────────────────────────────────────────────────────

def _parse_csv(value: str | None) -> List[str]:
    """Split comma-separated string, strip whitespace, drop empties."""
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def _expand_keywords(raw_roles: List[str]) -> List[str]:
    """Add synonym expansions for each role, then deduplicate."""
    expanded: list[str] = []
    seen: set[str] = set()

    for role in raw_roles:
        key = role.lower().strip()
        if key in seen:
            continue
        seen.add(key)
        expanded.append(role)

        for synonym in SYNONYM_MAP.get(key, []):
            if synonym not in seen:
                seen.add(synonym)
                expanded.append(synonym)

    return expanded


# ── Main builder ───────────────────────────────────────────────────────

def build_strategy(
    profile,      # CandidateProfile
    skills,       # List[CandidateSkill]
    preferences,  # CareerPreference (or None)
    search_prefs, # SearchPreferences
) -> SearchStrategy:
    """Build a SearchStrategy from database models."""

    # 1. Keywords from preferred roles + synonym expansion
    raw_roles = _parse_csv(
        getattr(preferences, "preferred_roles", None) if preferences else None
    )
    keywords = _expand_keywords(raw_roles)

    # 2. Add skill names as technology keywords
    for skill in (skills or []):
        name = (skill.name or "").strip()
        if name and name.lower() not in {k.lower() for k in keywords}:
            keywords.append(name)

    # 3. Add explicit search keywords from search preferences
    for kw in _parse_csv(getattr(search_prefs, "keywords", None)):
        if kw.lower() not in {k.lower() for k in keywords}:
            keywords.append(kw)

    # 4. Locations
    locations = _parse_csv(
        getattr(preferences, "preferred_locations", None) if preferences else None
    )

    # 5. Remote preference
    remote_only = bool(getattr(preferences, "remote_only", False)) if preferences else False

    # 6. Sources
    raw_sources = _parse_csv(getattr(search_prefs, "sources", None))
    sources = []
    for s in raw_sources:
        mapped = SOURCE_MAP.get(s.lower())
        if mapped and mapped not in sources:
            sources.append(mapped)

    # 7. Score threshold and result limit
    min_match_score = getattr(search_prefs, "min_match_score", 70.0) or 70.0
    max_results = getattr(search_prefs, "max_results_per_search", 10) or 10

    return SearchStrategy(
        keywords=keywords,
        locations=locations,
        remote_only=remote_only,
        sources=sources,
        min_match_score=min_match_score,
        max_results=max_results,
    )
