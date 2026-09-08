"""Application Validator.

Pre-submission validation of application packages.
Checks completeness, quality, and produces go/no-go decision.
"""

import logging
from typing import Any, Dict, List, Optional

from .application_package import ApplicationPackage, ValidationResult

logger = logging.getLogger(__name__)


class ApplicationValidator:
    """Validates application packages before submission."""

    def __init__(
        self,
        min_quality_score: float = 50.0,
        min_ats_score: float = 40.0,
        require_cover_letter: bool = True,
    ):
        self._min_quality = min_quality_score
        self._min_ats = min_ats_score
        self._require_cl = require_cover_letter

    def validate(
        self,
        package: ApplicationPackage,
        job: Optional[Dict[str, Any]] = None,
    ) -> ValidationResult:
        """Validate an application package.

        Args:
            package: The application package to validate.
            job: Optional job context for job-specific checks.

        Returns:
            ValidationResult with pass/fail and issues.
        """
        issues: List[str] = []
        warnings: List[str] = []
        scores: Dict[str, float] = {}

        # 1. Resume checks
        self._check_resume(package, issues, warnings, scores)

        # 2. Cover letter checks
        self._check_cover_letter(package, issues, warnings, scores)

        # 3. Screening completeness
        self._check_screening(package, issues, warnings, scores)

        # 4. Form data completeness
        self._check_form_data(package, issues, warnings, scores)

        # 5. Quality score
        self._check_quality(package, scores)

        # Calculate overall quality score
        quality_score = self._calculate_overall_score(scores)
        completeness = self._calculate_completeness(package)

        return ValidationResult(
            passed=len(issues) == 0,
            issues=issues,
            warnings=warnings,
            quality_score=quality_score,
            resume_quality=scores.get("resume_quality", 0.0),
            cover_letter_quality=scores.get("cl_quality", 0.0),
            ats_compatibility=scores.get("ats_compatibility", 0.0),
            completeness=completeness,
        )

    def _check_resume(
        self,
        package: ApplicationPackage,
        issues: List[str],
        warnings: List[str],
        scores: Dict[str, float],
    ):
        """Validate resume presence and quality."""
        if not package.resume_path:
            issues.append("Resume file is missing")
            return

        if not package.resume_text and not package.resume_highlights:
            warnings.append("Resume has no text content or highlights")

        scores["resume_quality"] = 70.0
        if package.resume_text:
            word_count = len(package.resume_text.split())
            if word_count < 50:
                warnings.append("Resume text is very short")
                scores["resume_quality"] = 40.0
            elif word_count > 1000:
                scores["resume_quality"] = 80.0

    def _check_cover_letter(
        self,
        package: ApplicationPackage,
        issues: List[str],
        warnings: List[str],
        scores: Dict[str, float],
    ):
        """Validate cover letter presence and quality."""
        if self._require_cl and not package.cover_letter_path and not package.cover_letter_text:
            issues.append("Cover letter is missing")
            return

        if not package.cover_letter_path and not package.cover_letter_text:
            warnings.append("No cover letter provided")
            scores["cl_quality"] = 0.0
            return

        text = package.cover_letter_text
        if text:
            word_count = len(text.split())
            if word_count < 30:
                warnings.append("Cover letter is very short")
                scores["cl_quality"] = 40.0
            elif word_count > 500:
                scores["cl_quality"] = 85.0
            else:
                scores["cl_quality"] = 70.0
        else:
            scores["cl_quality"] = 60.0

    def _check_screening(
        self,
        package: ApplicationPackage,
        issues: List[str],
        warnings: List[str],
        scores: Dict[str, float],
    ):
        """Validate screening answer completeness."""
        if not package.screening_answers:
            warnings.append("No screening answers provided")
            return

        flagged = [f for f in package.screening_flags if "Needs human" in f]
        if flagged:
            warnings.append(f"{len(flagged)} screening fields need human input")

    def _check_form_data(
        self,
        package: ApplicationPackage,
        issues: List[str],
        warnings: List[str],
        scores: Dict[str, float],
    ):
        """Validate form data completeness."""
        required_fields = ["full_name", "email"]
        form = package.form_data

        for field in required_fields:
            value = form.get(field, "")
            if not value:
                issues.append(f"Required form field '{field}' is empty")

    def _check_quality(
        self,
        package: ApplicationPackage,
        scores: Dict[str, float],
    ):
        """Use existing quality scorer if available."""
        scores.setdefault("resume_quality", 50.0)
        scores.setdefault("cl_quality", 50.0)
        scores.setdefault("ats_compatibility", 60.0)

    def _calculate_overall_score(self, scores: Dict[str, float]) -> float:
        """Calculate weighted overall quality score."""
        weights = {
            "resume_quality": 0.4,
            "cl_quality": 0.3,
            "ats_compatibility": 0.3,
        }
        total = 0.0
        weight_sum = 0.0
        for key, weight in weights.items():
            if key in scores:
                total += scores[key] * weight
                weight_sum += weight

        return total / weight_sum if weight_sum > 0 else 0.0

    def _calculate_completeness(self, package: ApplicationPackage) -> float:
        """Calculate what percentage of the package is complete."""
        checks = [
            bool(package.resume_path),
            bool(package.cover_letter_path or package.cover_letter_text),
            bool(package.screening_answers),
            bool(package.form_data.get("full_name")),
            bool(package.form_data.get("email")),
        ]
        return sum(checks) / len(checks) * 100
