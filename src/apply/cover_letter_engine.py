"""Cover Letter Evidence Engine — generates evidence-backed cover letters.

Uses the EvidenceStore and WritingStyleAnalyzer to produce
personalized, evidence-backed cover letters instead of hardcoded templates.
"""
from typing import Dict, List, Optional

from ..candidate.evidence_store import EvidenceStore
from .style_analyzer import WritingStyleAnalyzer, StyleProfile


class CoverLetterEvidenceEngine:
    """Generates cover letters using evidence from the candidate graph."""

    def __init__(
        self,
        evidence_store: EvidenceStore,
        candidate_email: str,
    ):
        self.store = evidence_store
        self.email = candidate_email
        self._profile = None
        self._skills = None
        self._experiences = None
        self._projects = None
        self._style = None

    def _load_evidence(self):
        """Lazy-load candidate evidence."""
        if self._profile is not None:
            return

        self._profile = self.store.get_profile(self.email)
        if not self._profile:
            return

        self._skills = self.store.get_skills(self._profile.id)
        self._experiences = self.store.get_experiences(self._profile.id)
        self._projects = self.store.get_projects(self._profile.id)

    def generate(
        self,
        job: Dict,
        style_samples: Optional[List[str]] = None,
    ) -> str:
        """
        Generate a tailored cover letter for a specific job.

        Args:
            job: Job dict with title, company, description.
            style_samples: Optional writing samples for style matching.

        Returns:
            Generated cover letter text.
        """
        self._load_evidence()

        if not self._profile:
            return self._generate_fallback(job)

        # Analyze style if samples provided
        if style_samples:
            analyzer = WritingStyleAnalyzer()
            self._style = analyzer.analyze(style_samples)

        # Build the letter
        parts = []
        parts.append(self._greeting(job))
        parts.append(self._opening(job))
        parts.append(self._body_paragraphs(job))
        parts.append(self._closing())
        parts.append(self._signature())

        return "\n\n".join(p for p in parts if p)

    def _greeting(self, job: Dict) -> str:
        """Generate greeting."""
        if self._style and self._style.preferred_greeting:
            return self._style.preferred_greeting
        return "Dear Hiring Manager,"

    def _opening(self, job: Dict) -> str:
        """Generate opening paragraph."""
        title = job.get("title", "the position")
        company = job.get("company", "your company")
        job_desc = (job.get("description", "") or "").lower()

        # Detect key themes from job
        themes = []
        if any(kw in job_desc for kw in ["llm", "langchain", "gen ai"]):
            themes.append("LLM applications")
        if any(kw in job_desc for kw in ["rag", "retrieval"]):
            themes.append("RAG architectures")
        if any(kw in job_desc for kw in ["agent", "agentic"]):
            themes.append("agentic AI systems")
        if any(kw in job_desc for kw in ["ml", "machine learning"]):
            themes.append("machine learning")
        if any(kw in job_desc for kw in ["production", "deploy"]):
            themes.append("production systems")

        themes_text = " and ".join(themes[:2]) if themes else "AI applications"

        years = self._profile.years_experience or "several years"

        return (
            f"I am writing to express my strong interest in the "
            f"{title} role at {company}. With {years} years of "
            f"production experience building {themes_text}, I am "
            f"excited about the opportunity to contribute to "
            f"{company}'s AI initiatives."
        )

    def _body_paragraphs(self, job: Dict) -> str:
        """Generate body paragraphs with evidence."""
        paragraphs = []

        # Most relevant experience
        exp_paragraph = self._experience_paragraph(job)
        if exp_paragraph:
            paragraphs.append(exp_paragraph)

        # Skills match
        skills_paragraph = self._skills_paragraph(job)
        if skills_paragraph:
            paragraphs.append(skills_paragraph)

        # Why this company
        why_paragraph = self._why_company_paragraph(job)
        if why_paragraph:
            paragraphs.append(why_paragraph)

        return "\n\n".join(paragraphs)

    def _experience_paragraph(self, job: Dict) -> str:
        """Highlight most relevant experience."""
        if not self._experiences:
            return ""

        current = next(
            (e for e in self._experiences if e.is_current),
            self._experiences[0] if self._experiences else None,
        )
        if not current:
            return ""

        achievement_texts = []
        for a in current.achievements[:3]:
            text = a.description
            if a.metric:
                text += f" — {a.metric}"
            achievement_texts.append(text)

        if not achievement_texts:
            return (
                f"In my current role as {current.role} at "
                f"{current.company}, I have contributed to key "
                f"AI initiatives and gained hands-on experience "
                f"with production AI systems."
            )

        bullets = "\n".join(f"  - {a}" for a in achievement_texts)
        return (
            f"In my current role as {current.role} at "
            f"{current.company}, I have:\n{bullets}"
        )

    def _skills_paragraph(self, job: Dict) -> str:
        """Highlight relevant skills."""
        if not self._skills:
            return ""

        job_desc = (job.get("description", "") or "").lower()

        # Find skills that match job keywords
        matched_skills = []
        for skill in self._skills:
            if skill.name.lower() in job_desc:
                matched_skills.append(skill.name)

        if not matched_skills:
            # Just use primary skills
            matched_skills = [
                s.name for s in self._skills if s.is_primary
            ][:5]

        if not matched_skills:
            return ""

        skills_text = ", ".join(matched_skills[:6])
        return (
            f"My technical expertise in {skills_text} aligns "
            f"closely with this position's requirements, and I am "
            f"confident in my ability to contribute immediately "
            f"to your team."
        )

    def _why_company_paragraph(self, job: Dict) -> str:
        """Generate why-this-company paragraph."""
        company = job.get("company", "your company")
        job_desc = (job.get("description", "") or "").lower()

        # Detect what the company works on
        topics = []
        if "llm" in job_desc or "language model" in job_desc:
            topics.append("large language models")
        if "production" in job_desc:
            topics.append("production AI systems")
        if "scale" in job_desc or "enterprise" in job_desc:
            topics.append("scalable AI solutions")
        if "research" in job_desc:
            topics.append("AI research")

        if topics:
            topics_text = " and ".join(topics[:2])
            return (
                f"I am particularly drawn to {company}'s work in "
                f"{topics_text}. I believe my experience would "
                f"enable me to make meaningful contributions to "
                f"your team's goals."
            )

        return (
            f"I am excited about {company}'s mission and believe "
            f"my skills and experience align well with your team's "
            f"needs. I would welcome the opportunity to discuss "
            f"how I can contribute."
        )

    def _closing(self) -> str:
        """Generate closing paragraph."""
        if self._style and self._style.preferred_closing:
            # Just the closing line, not the full signature
            return (
                "I look forward to discussing how my skills and "
                "experience align with your needs."
            )
        return (
            "I look forward to discussing how my skills and "
            "experience align with your needs. Thank you for "
            "considering my application."
        )

    def _signature(self) -> str:
        """Generate signature."""
        name = self._profile.name if self._profile else "Applicant"
        email = self._profile.email if self._profile else ""
        phone = self._profile.phone if self._profile else ""

        lines = ["Best regards,"]
        lines.append(name)
        if email:
            lines.append(email)
        if phone:
            lines.append(phone)
        return "\n".join(lines)

    def _generate_fallback(self, job: Dict) -> str:
        """Generate a basic cover letter when no evidence is available."""
        title = job.get("title", "the position")
        company = job.get("company", "your company")

        return (
            f"Dear Hiring Manager,\n\n"
            f"I am writing to express my interest in the "
            f"{title} role at {company}. "
            f"I believe my skills and experience make me a "
            f"strong candidate for this position.\n\n"
            f"I look forward to discussing this opportunity "
            f"with you.\n\n"
            f"Best regards,\nApplicant"
        )
