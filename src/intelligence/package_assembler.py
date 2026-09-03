"""Package Assembler.

Orchestrates the full application package assembly pipeline:
plan → resume → cover letter → screening → validate → package.
"""
import logging
from typing import Any, Dict, List, Optional

from .application_package import ApplicationPackage, ApplicationStrategy
from .application_planner import ApplicationPlanner
from .resume_strategy import ResumeStrategy
from .screening_pipeline import ScreeningPipeline
from .application_validator import ApplicationValidator

logger = logging.getLogger(__name__)


class PackageAssembler:
    """Assembles complete application packages."""

    def __init__(
        self,
        candidate_profile: Dict[str, Any],
        candidate_skills: List[str],
        preferences: Optional[Dict[str, Any]] = None,
        cover_letter_engine=None,
        renderer=None,
        evidence_store=None,
    ):
        self._profile = candidate_profile
        self._skills = candidate_skills
        self._preferences = preferences or {}
        self._cl_engine = cover_letter_engine
        self._renderer = renderer

        self._planner = ApplicationPlanner(candidate_profile, candidate_skills, self._preferences)
        self._resume_strategy = ResumeStrategy(candidate_profile, candidate_skills, evidence_store)
        self._screening = ScreeningPipeline(self._build_screening_data())
        self._validator = ApplicationValidator()

    def assemble(
        self,
        job: Dict[str, Any],
        match_report: Optional[Dict[str, Any]] = None,
        evidence_mapping: Optional[Dict[str, Any]] = None,
        evidence_summary: Optional[Dict[str, Any]] = None,
        form_fields: Optional[List[Dict[str, str]]] = None,
    ) -> ApplicationPackage:
        """Assemble a complete application package for a job.

        Args:
            job: Job dict with title, description, company, id, etc.
            match_report: V2 match report (optional).
            evidence_mapping: Evidence mapping result (optional).
            evidence_summary: From EvidenceStore (optional).
            form_fields: ATS form field definitions (optional).

        Returns:
            ApplicationPackage ready for validation and approval.
        """
        # 1. Plan
        strategy = self._planner.plan(job, match_report, evidence_mapping)
        strategy_dict = strategy.to_dict()

        # 2. Resume
        resume_data = self._resume_strategy.build(job, strategy_dict, evidence_summary)
        resume_text = self._extract_resume_text(resume_data)

        resume_path = None
        if self._renderer and self._renderer.is_available():
            try:
                config = self._resume_strategy.get_renderer_config(resume_data)
                company_slug = job.get("company", "unknown").replace(" ", "_")
                result = self._renderer.render(config, filename_prefix=company_slug)
                if result.success:
                    resume_path = result.docx_path
            except Exception as e:
                logger.warning("Resume rendering failed: %s", e)

        # 3. Cover letter
        cover_letter_text, cover_letter_path = self._generate_cover_letter(
            job, strategy, resume_data
        )

        # 4. Screening
        screening_fields = form_fields or self._default_screening_fields()
        screening_result = self._screening.answer_all(screening_fields, job)

        # 5. Form data (rich)
        form_data = self._build_rich_form_data(
            job, resume_text, cover_letter_text, screening_result.answers, match_report
        )

        # 6. Build package
        package = ApplicationPackage(
            job_id=job.get("id", 0),
            candidate_id=self._profile.get("candidate_id", 1),
            resume_path=resume_path,
            resume_text=resume_text,
            resume_variant=strategy.resume_variant,
            resume_highlights=resume_data.highlights,
            cover_letter_path=cover_letter_path,
            cover_letter_text=cover_letter_text,
            cover_letter_style=strategy.cover_letter_style,
            screening_answers=screening_result.answers,
            screening_flags=screening_result.flags,
            form_data=form_data,
            strategy=strategy_dict,
            status="draft",
        )

        # 7. Validate
        validation = self._validator.validate(package, job)
        package.quality_score = validation.quality_score
        package.validation_passed = validation.passed
        package.validation_issues = validation.issues
        package.status = "validated" if validation.passed else "needs_review"

        return package

    def _generate_cover_letter(
        self,
        job: Dict[str, Any],
        strategy: ApplicationStrategy,
        resume_data,
    ) -> tuple:
        """Generate cover letter text and optional path."""
        text = ""
        path = None

        if strategy.cover_letter_style == "evidence" and self._cl_engine:
            try:
                text = self._cl_engine.generate(job)
            except Exception as e:
                logger.warning("Evidence cover letter failed: %s", e)
                text = self._generate_fallback_cl(job)
        else:
            text = self._generate_fallback_cl(job)

        return text, path

    def _generate_fallback_cl(self, job: Dict[str, Any]) -> str:
        """Generate a basic fallback cover letter."""
        company = job.get("company", "your team")
        title = job.get("title", "the position")
        return (
            f"Dear Hiring Manager,\n\n"
            f"I am writing to express my interest in the {title} position at {company}. "
            f"With my background in AI engineering and production system development, "
            f"I believe I would be a strong addition to your team.\n\n"
            f"I look forward to discussing how my skills and experience align with your needs.\n\n"
            f"Best regards,\n{self._profile.get('name', 'Candidate')}"
        )

    def _extract_resume_text(self, resume_data) -> str:
        """Extract plain text from resume data."""
        parts = []
        if resume_data.title:
            parts.append(resume_data.title)
        if resume_data.summary:
            parts.append(resume_data.summary)
        for skill in resume_data.skills:
            parts.append(skill.get("items", ""))
        for exp in resume_data.experiences:
            parts.append(f"{exp.get('role', '')} at {exp.get('company', '')}")
            for bullet in exp.get("bullets", []):
                parts.append(bullet)
        return "\n".join(parts)

    def _build_rich_form_data(
        self,
        job: Dict[str, Any],
        resume_text: str,
        cover_letter_text: str,
        screening_answers: Dict[str, str],
        match_report: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Build rich form data bundle."""
        return {
            "full_name": self._profile.get("name", ""),
            "email": self._profile.get("email", ""),
            "phone": self._profile.get("phone", ""),
            "location": self._profile.get("location", ""),
            "linkedin": self._profile.get("linkedin", ""),
            "github": self._profile.get("github", ""),
            "resume_text": resume_text,
            "cover_letter_text": cover_letter_text,
            "screening_answers": screening_answers,
            "job_context": {
                "title": job.get("title", ""),
                "company": job.get("company", ""),
                "description": job.get("description", "")[:500],
                "url": job.get("url", ""),
            },
            "match_summary": {
                "score": match_report.get("score", 0) if match_report else 0,
                "recommendation": match_report.get("recommendation", "") if match_report else "",
            },
        }

    def _build_screening_data(self) -> Dict[str, Any]:
        """Build screening data from profile."""
        return {
            "profile": self._profile,
            "skills": self._skills,
            "preferences": self._preferences,
        }

    def _default_screening_fields(self) -> List[Dict[str, str]]:
        """Default screening fields if none provided."""
        return [
            {"name": "first_name", "label": "First Name", "type": "text"},
            {"name": "last_name", "label": "Last Name", "type": "text"},
            {"name": "email", "label": "Email", "type": "email"},
            {"name": "phone", "label": "Phone", "type": "tel"},
            {"name": "visa", "label": "Do you require visa sponsorship?", "type": "yes_no"},
            {"name": "relocate", "label": "Are you willing to relocate?", "type": "yes_no"},
        ]
