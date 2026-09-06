"""Personalized Telegram digest builder.

Transforms search results into a rich Markdown message for Telegram delivery.
Shows all matched jobs with match explanations and skill gap analysis.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


class PersonalizedDigest:
    """Build personalized Telegram digest messages."""

    def build(
        self,
        search_run: Any,
        ranked_jobs: List[Dict],
        profile_name: str = "",
    ) -> str:
        """Build a full Markdown digest for Telegram.

        Args:
            search_run: SearchRun model instance with search metrics.
            ranked_jobs: List of scored/ranked job dicts.
            profile_name: User's display name.
        """
        greeting = f"Hello {profile_name}!" if profile_name else "Hello!"
        lines = [
            f"🔍 *Your Job Search*",
            "",
            greeting,
            "",
            f"Found *{search_run.jobs_discovered}* opportunities.",
            f"*{search_run.jobs_matched}* strong matches after filtering.",
            "",
        ]

        # Job listings
        if ranked_jobs:
            lines.append("🔥 *Matches*")
            lines.append("")
            for idx, job in enumerate(ranked_jobs, 1):
                lines.append(self._build_job_block(idx, job))
        else:
            lines.append("No strong matches found this cycle.")
            lines.append("Try broadening your search keywords or lowering the minimum score.")

        # Summary footer
        lines.append("")
        lines.append(self._build_summary(search_run))

        return "\n".join(lines)

    def _build_job_block(self, idx: int, job: Dict) -> str:
        """Format a single job entry with explanation."""
        title = job.get("title", "Unknown Title")
        company = job.get("company", job.get("company_name", "Unknown"))
        score = job.get("match_score", 0)
        location = job.get("location", "")
        url = job.get("url", "")

        header = f"*{idx}. {title}*"
        subline = f"   {company}"
        if location:
            subline += f" | {location}"
        subline += f" | Match: {score:.0f}%"

        parts = [header, subline]

        # Skill matches
        skill_matches = job.get("skill_matches", [])
        skill_gaps = job.get("skill_gaps", [])
        fit = job.get("fit_breakdown", {})

        if skill_matches:
            matched_str = ", ".join(skill_matches[:5])
            parts.append(f"   ✓ {matched_str} match your skills")

        if skill_gaps:
            gaps_str = ", ".join(skill_gaps[:3])
            parts.append(f"   ⚠ {gaps_str} requested but not in profile")

        # Location preference
        if job.get("remote"):
            parts.append("   ✓ Remote position")

        # View link
        if url:
            parts.append(f"   [View Job]({url})")

        parts.append("")
        return "\n".join(parts)

    def _build_summary(self, search_run: Any) -> str:
        """Build the search statistics footer."""
        parts = ["📊 *Search Summary*"]

        stats = []
        if hasattr(search_run, "sources_attempted") and search_run.sources_attempted:
            stats.append(f"Sources: {search_run.sources_attempted}")
        if hasattr(search_run, "jobs_discovered") and search_run.jobs_discovered:
            stats.append(f"Discovered: {search_run.jobs_discovered}")
        if hasattr(search_run, "jobs_after_dedup") and search_run.jobs_after_dedup:
            deduped = search_run.jobs_discovered - search_run.jobs_after_dedup
            if deduped > 0:
                stats.append(f"Duplicates: {deduped}")
        if hasattr(search_run, "jobs_after_history_filter") and search_run.jobs_after_history_filter:
            seen = search_run.jobs_after_dedup - search_run.jobs_after_history_filter
            if seen > 0:
                stats.append(f"Previously seen: {seen}")
        if hasattr(search_run, "jobs_matched"):
            stats.append(f"Matched: {search_run.jobs_matched}")

        if stats:
            parts.append(" | ".join(stats))

        if hasattr(search_run, "duration_ms") and search_run.duration_ms:
            seconds = search_run.duration_ms / 1000
            parts.append(f"Duration: {seconds:.1f}s")

        return "\n".join(parts)

    def build_short_summary(self, search_run: Any) -> str:
        """Build a brief one-line summary for notifications."""
        return (
            f"Search complete: {search_run.jobs_matched} jobs matched "
            f"from {search_run.jobs_discovered} discovered"
        )
