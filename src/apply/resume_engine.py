"""Resume Evidence Engine — selects relevant evidence for a specific job.

Given a job description and the candidate's evidence graph,
selects the most relevant skills, experiences, and projects
to include in a tailored resume.
"""

from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class EvidenceSelection:
    """Selected evidence for a resume."""

    skills: List[Dict] = field(default_factory=list)
    experiences: List[Dict] = field(default_factory=list)
    projects: List[Dict] = field(default_factory=list)
    summary: str = ""
    title: str = ""

    def to_dict(self) -> dict:
        return {
            "skills": self.skills,
            "experiences": self.experiences,
            "projects": self.projects,
            "summary": self.summary,
            "title": self.title,
        }


class EvidenceSelector:
    """Selects the most relevant evidence for a job."""

    def select_skills(
        self,
        all_skills: List[Dict],
        job_description: str,
        max_categories: int = 6,
    ) -> List[Dict]:
        """
        Select and reorder skill categories based on job relevance.

        Args:
            all_skills: List of skill dicts with 'category' and 'items'.
            job_description: The job description text.
            max_categories: Maximum skill categories to include.

        Returns:
            Reordered and filtered list of skill categories.
        """
        if not all_skills:
            return []

        desc_lower = job_description.lower()

        # Score each category by relevance to job
        scored = []
        for skill in all_skills:
            items_text = skill.get("items", "").lower()
            category_text = skill.get("category", "").lower()

            # Count keyword overlaps
            items_words = set(items_text.split())
            desc_words = set(desc_lower.split())
            overlap = len(items_words & desc_words)

            # Boost categories that match job keywords
            boost = 0
            if any(kw in desc_lower for kw in ["llm", "langchain", "rag"]):
                if "llm" in category_text or "genai" in category_text:
                    boost += 5
            if any(kw in desc_lower for kw in ["ml", "machine learning", "pytorch"]):
                if "ml" in category_text or "fine-tun" in category_text:
                    boost += 3
            if any(kw in desc_lower for kw in ["docker", "kubernetes", "deploy"]):
                if "cloud" in category_text or "devops" in category_text:
                    boost += 3
            if any(kw in desc_lower for kw in ["fastapi", "django", "api", "backend"]):
                if "backend" in category_text:
                    boost += 3

            scored.append((skill, overlap + boost))

        # Sort by relevance score
        scored.sort(key=lambda x: x[1], reverse=True)

        # Return top N categories
        return [skill for skill, _ in scored[:max_categories]]

    def select_experiences(
        self,
        all_experiences: List[Dict],
        job_description: str,
        max_experiences: int = 3,
    ) -> List[Dict]:
        """
        Select and reorder experiences based on job relevance.

        Also selects the most relevant bullets for each experience.
        """
        if not all_experiences:
            return []

        desc_lower = job_description.lower()

        # Score each experience
        scored = []
        for exp in all_experiences:
            bullets = exp.get("bullets", [])
            _role = exp.get("role", "").lower()
            _company = exp.get("company", "").lower()

            # Score based on bullet relevance
            bullet_scores = []
            for bullet in bullets:
                bullet_lower = bullet.lower()
                # Count meaningful word overlaps
                bullet_words = set(bullet_lower.split())
                desc_words = set(desc_lower.split())
                overlap = len(bullet_words & desc_words)
                bullet_scores.append((bullet, overlap))

            # Sort bullets by relevance
            bullet_scores.sort(key=lambda x: x[1], reverse=True)
            exp_score = sum(score for _, score in bullet_scores[:3])

            # Boost current roles
            if exp.get("is_current"):
                exp_score += 5

            scored.append((exp, exp_score, bullet_scores))

        # Sort experiences by score
        scored.sort(key=lambda x: x[1], reverse=True)

        # Select top experiences with their best bullets
        result = []
        for exp, _, bullet_scores in scored[:max_experiences]:
            # Take top 5 bullets (or fewer)
            best_bullets = [b for b, _ in bullet_scores[:5]]
            result.append(
                {
                    **exp,
                    "bullets": best_bullets,
                }
            )

        return result

    def select_projects(
        self,
        all_projects: List[Dict],
        job_description: str,
        max_projects: int = 2,
    ) -> List[Dict]:
        """Select most relevant projects."""
        if not all_projects:
            return []

        desc_lower = job_description.lower()

        scored = []
        for project in all_projects:
            name = project.get("name", "").lower()
            desc = project.get("description", "").lower()
            techs = project.get("technologies", "").lower()

            combined = f"{name} {desc} {techs}"
            words = set(combined.split())
            desc_words = set(desc_lower.split())
            overlap = len(words & desc_words)

            scored.append((project, overlap))

        scored.sort(key=lambda x: x[1], reverse=True)
        return [p for p, _ in scored[:max_projects]]

    def generate_summary(
        self,
        job_description: str,
        candidate_title: str = "AI Engineer",
        years_experience: str = "1.5+",
    ) -> str:
        """Generate a tailored summary for the job."""
        desc_lower = job_description.lower()

        # Detect key themes
        themes = []
        if any(kw in desc_lower for kw in ["llm", "langchain", "gpt", "gen ai"]):
            themes.append("LLM applications")
        if any(kw in desc_lower for kw in ["rag", "retrieval", "search"]):
            themes.append("RAG architectures")
        if any(kw in desc_lower for kw in ["agent", "agentic", "tool use"]):
            themes.append("agentic AI systems")
        if any(kw in desc_lower for kw in ["ml", "machine learning", "pytorch"]):
            themes.append("machine learning")
        if any(kw in desc_lower for kw in ["deploy", "production", "docker"]):
            themes.append("production deployments")
        if any(kw in desc_lower for kw in ["document", "ocr", "pdf"]):
            themes.append("document intelligence")

        if not themes:
            themes = ["LLM applications", "agentic AI systems"]

        themes_text = ", ".join(themes[:3])

        return (
            f"{candidate_title} with {years_experience} years of production "
            f"experience building {themes_text}. "
            f"Proficient in Python with hands-on expertise in "
            f"LangChain, LangGraph, RAG architectures, and agentic workflows. "
            f"Experienced with LLM API integration, production API deployment, "
            f"and LLMOps best practices."
        )

    def generate_title(self, job_title: str) -> str:
        """Generate a tailored resume title based on job title."""
        title_lower = job_title.lower()

        if any(kw in title_lower for kw in ["llm", "gen ai", "generative"]):
            return "Gen AI Engineer | LLM Applications & Agentic Systems"
        if any(kw in title_lower for kw in ["ml", "machine learning"]):
            return "ML Engineer | Machine Learning & AI Systems"
        if any(kw in title_lower for kw in ["data scientist"]):
            return "Data Scientist | ML & Analytics"
        if any(kw in title_lower for kw in ["nlp"]):
            return "NLP Engineer | Language AI & Text Processing"
        if any(kw in title_lower for kw in ["computer vision"]):
            return "Computer Vision Engineer | Image AI"
        if any(kw in title_lower for kw in ["backend", "software"]):
            return "Software Engineer | Backend & AI Systems"

        return "AI Engineer | LLM Applications & Agentic Systems"


class ResumeEvidenceEngine:
    """Orchestrates evidence selection for resume generation."""

    def __init__(self):
        self.selector = EvidenceSelector()

    def build_evidence(
        self,
        evidence_summary: Dict,
        job: Dict,
    ) -> EvidenceSelection:
        """
        Build tailored evidence for a specific job.

        Args:
            evidence_summary: From EvidenceStore.get_evidence_summary().
            job: Job dict with title, description, etc.

        Returns:
            EvidenceSelection with tailored evidence.
        """
        job_desc = job.get("description", "")
        job_title = job.get("title", "")

        # Select skills
        skills = self.selector.select_skills(
            evidence_summary.get("skills", []),
            job_desc,
        )

        # Select experiences
        experiences = self.selector.select_experiences(
            evidence_summary.get("experiences", []),
            job_desc,
        )

        # Select projects
        projects = self.selector.select_projects(
            evidence_summary.get("projects", []),
            job_desc,
        )

        # Generate tailored summary
        profile = evidence_summary.get("profile", {})
        summary = self.selector.generate_summary(
            job_desc,
            candidate_title=profile.get("title", "AI Engineer"),
            years_experience=str(profile.get("years_experience", "1.5+")),
        )

        # Generate tailored title
        title = self.selector.generate_title(job_title)

        return EvidenceSelection(
            skills=skills,
            experiences=experiences,
            projects=projects,
            summary=summary,
            title=title,
        )
