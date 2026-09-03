"""Application Package data model.

Central data structure for Phase 6 — Application Intelligence.
Bundles all artifacts needed to submit a job application.
"""
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ApplicationStrategy:
    """What the ApplicationPlanner decides for a specific job."""
    resume_variant: str = "standard"  # standard, senior, entry_level
    cover_letter_style: str = "evidence"  # evidence, ai, template
    emphasis_areas: List[str] = field(default_factory=list)
    screening_approach: str = "evidence"  # evidence, ai, hybrid
    priority: str = "normal"  # high, normal, low
    reasoning: str = ""

    def to_dict(self) -> dict:
        return {
            "resume_variant": self.resume_variant,
            "cover_letter_style": self.cover_letter_style,
            "emphasis_areas": self.emphasis_areas,
            "screening_approach": self.screening_approach,
            "priority": self.priority,
            "reasoning": self.reasoning,
        }


@dataclass
class ValidationResult:
    """Pre-submission validation result."""
    passed: bool = False
    issues: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    quality_score: float = 0.0
    resume_quality: float = 0.0
    cover_letter_quality: float = 0.0
    ats_compatibility: float = 0.0
    completeness: float = 0.0

    def to_dict(self) -> dict:
        return {
            "passed": self.passed,
            "issues": self.issues,
            "warnings": self.warnings,
            "quality_score": self.quality_score,
            "resume_quality": self.resume_quality,
            "cover_letter_quality": self.cover_letter_quality,
            "ats_compatibility": self.ats_compatibility,
            "completeness": self.completeness,
        }


@dataclass
class ApplicationPackage:
    """Complete application package ready for human review/approval.

    Bundles resume, cover letter, screening answers, form data,
    quality scores, and validation results into a single object.
    """
    job_id: int = 0
    candidate_id: int = 1

    # Resume
    resume_path: Optional[str] = None
    resume_text: str = ""
    resume_variant: str = "standard"
    resume_highlights: List[str] = field(default_factory=list)

    # Cover Letter
    cover_letter_path: Optional[str] = None
    cover_letter_text: str = ""
    cover_letter_style: str = "evidence"

    # Screening
    screening_answers: Dict[str, str] = field(default_factory=dict)
    screening_flags: List[str] = field(default_factory=list)

    # Rich form data
    form_data: Dict[str, Any] = field(default_factory=dict)

    # Quality
    quality_score: float = 0.0
    validation_passed: bool = False
    validation_issues: List[str] = field(default_factory=list)

    # Strategy
    strategy: Dict = field(default_factory=dict)

    # Status
    status: str = "draft"  # draft, validated, approved, submitted

    def to_dict(self) -> dict:
        return {
            "job_id": self.job_id,
            "candidate_id": self.candidate_id,
            "resume_path": self.resume_path,
            "resume_variant": self.resume_variant,
            "resume_highlights": self.resume_highlights,
            "cover_letter_path": self.cover_letter_path,
            "cover_letter_style": self.cover_letter_style,
            "screening_answers": self.screening_answers,
            "screening_flags": self.screening_flags,
            "form_data": self.form_data,
            "quality_score": self.quality_score,
            "validation_passed": self.validation_passed,
            "validation_issues": self.validation_issues,
            "strategy": self.strategy,
            "status": self.status,
        }

    def is_ready(self) -> bool:
        """Check if package is ready for submission."""
        return (
            self.validation_passed
            and self.status == "validated"
            and self.resume_path is not None
        )

    def mark_approved(self):
        """User has approved this package."""
        if self.status != "validated":
            raise ValueError(f"Cannot approve package in '{self.status}' status; must be 'validated'")
        self.status = "approved"

    def mark_submitted(self):
        """Package has been submitted."""
        if self.status != "approved":
            raise ValueError(f"Cannot submit package in '{self.status}' status; must be 'approved'")
        self.status = "submitted"
