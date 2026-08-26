"""Application Quality Scorer.

Evaluates the quality of a prepared application (resume + cover letter)
against the job requirements before submission.
"""
from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class QualityReport:
    """Quality assessment of an application package."""

    overall_score: int = 0  # 0-100
    resume_score: int = 0
    cover_letter_score: int = 0
    evidence_alignment: int = 0
    ats_compatibility: int = 0
    requirement_coverage: int = 0
    risk_level: str = "unknown"  # low, medium, high
    issues: List[str] = field(default_factory=list)
    strengths: List[str] = field(default_factory=list)
    recommendation: str = "review"  # apply, review, do_not_apply

    def to_dict(self) -> dict:
        return {
            "overall_score": self.overall_score,
            "resume_score": self.resume_score,
            "cover_letter_score": self.cover_letter_score,
            "evidence_alignment": self.evidence_alignment,
            "ats_compatibility": self.ats_compatibility,
            "requirement_coverage": self.requirement_coverage,
            "risk_level": self.risk_level,
            "issues": self.issues,
            "strengths": self.strengths,
            "recommendation": self.recommendation,
        }


class ApplicationQualityScorer:
    """Scores the quality of a prepared application."""

    def score(
        self,
        job: Dict,
        resume_text: str,
        cover_letter_text: str,
        candidate_skills: List[str],
        candidate_experience_years: float = None,
    ) -> QualityReport:
        """
        Score an application package.

        Args:
            job: Job dict with requirements, description, etc.
            resume_text: Generated resume text content.
            cover_letter_text: Generated cover letter text.
            candidate_skills: List of candidate skill names.
            candidate_experience_years: Years of experience.
        """
        report = QualityReport()

        report.resume_score = self._score_resume(resume_text, job)
        report.cover_letter_score = self._score_cover_letter(
            cover_letter_text, job
        )
        report.evidence_alignment = self._score_evidence_alignment(
            resume_text, candidate_skills
        )
        report.ats_compatibility = self._score_ats_compatibility(resume_text)
        report.requirement_coverage = self._score_requirement_coverage(
            resume_text, job
        )

        # Weighted overall score
        report.overall_score = int(
            report.resume_score * 0.25
            + report.cover_letter_score * 0.20
            + report.evidence_alignment * 0.25
            + report.ats_compatibility * 0.10
            + report.requirement_coverage * 0.20
        )

        # Identify issues and strengths
        self._assess_risks(report, job, resume_text, candidate_experience_years)
        self._assess_strengths(report, job, resume_text)

        # Set recommendation
        report.recommendation = self._get_recommendation(report)
        report.risk_level = self._get_risk_level(report)

        return report

    def _score_resume(self, resume_text: str, job: Dict) -> int:
        """Score resume quality."""
        if not resume_text:
            return 0

        score = 50  # Base

        # Length check (1-2 pages ideal)
        word_count = len(resume_text.split())
        if 300 <= word_count <= 800:
            score += 15
        elif word_count < 200:
            score -= 10

        # Has contact info
        if "@" in resume_text:
            score += 5

        # Has skills section
        if any(
            kw in resume_text.lower()
            for kw in ["skills", "technologies", "proficiencies"]
        ):
            score += 10

        # Has experience section
        if any(
            kw in resume_text.lower()
            for kw in ["experience", "employment", "work history"]
        ):
            score += 10

        return min(100, max(0, score))

    def _score_cover_letter(self, cover_letter: str, job: Dict) -> int:
        """Score cover letter quality."""
        if not cover_letter:
            return 0

        score = 50  # Base

        # Length check (150-400 words ideal)
        word_count = len(cover_letter.split())
        if 150 <= word_count <= 400:
            score += 15
        elif word_count < 100:
            score -= 10

        # Mentions company name
        company = job.get("company", "")
        if company and company.lower() in cover_letter.lower():
            score += 10

        # Mentions position title
        title = job.get("title", "")
        if title and any(
            word in cover_letter.lower() for word in title.lower().split()
        ):
            score += 10

        # Has call to action
        if any(
            kw in cover_letter.lower()
            for kw in ["look forward", "discuss", "opportunity", "contact"]
        ):
            score += 5

        return min(100, max(0, score))

    def _score_evidence_alignment(
        self, resume_text: str, candidate_skills: List[str]
    ) -> int:
        """Score how well resume aligns with candidate's actual skills."""
        if not resume_text or not candidate_skills:
            return 50

        resume_lower = resume_text.lower()
        matched = sum(
            1 for skill in candidate_skills if skill.lower() in resume_lower
        )
        ratio = matched / len(candidate_skills)

        # Want 60-80% coverage (not too much, not too little)
        if 0.6 <= ratio <= 0.85:
            return 90
        elif 0.4 <= ratio < 0.6 or 0.85 < ratio <= 0.95:
            return 75
        elif ratio < 0.4:
            return 50
        else:
            return 60  # Too much keyword stuffing

    def _score_ats_compatibility(self, resume_text: str) -> int:
        """Score ATS (Applicant Tracking System) compatibility."""
        if not resume_text:
            return 0

        score = 70  # Base

        # Check for common ATS issues
        # No tables/bullets represented as weird chars
        if "\t" in resume_text:
            score -= 5

        # Has proper section headers
        section_keywords = [
            "experience", "education", "skills", "summary",
        ]
        found = sum(
            1
            for kw in section_keywords
            if kw in resume_text.lower()
        )
        if found >= 2:
            score += 15
        elif found >= 1:
            score += 5

        return min(100, max(0, score))

    def _score_requirement_coverage(
        self, resume_text: str, job: Dict
    ) -> int:
        """Score how many job requirements are addressed in resume."""
        description = (job.get("description", "") or "").lower()
        resume_lower = resume_text.lower()

        if not description:
            return 60

        # Extract likely requirements from description
        requirement_keywords = [
            kw.strip()
            for kw in description.replace(",", " ").split()
            if len(kw) > 3 and kw.isalpha()
        ]

        # Remove common filler words
        fillers = {
            "the", "and", "for", "with", "this", "that", "will", "are",
            "our", "your", "have", "been", "from", "they", "their",
            "would", "could", "should", "about", "into", "more",
        }
        requirement_keywords = [
            kw for kw in requirement_keywords if kw not in fillers
        ]

        if not requirement_keywords:
            return 60

        matched = sum(
            1 for kw in requirement_keywords[:20] if kw in resume_lower
        )
        ratio = matched / min(len(requirement_keywords), 20)

        return min(100, int(50 + ratio * 50))

    def _assess_risks(
        self,
        report: QualityReport,
        job: Dict,
        resume_text: str,
        experience_years: float,
    ) -> None:
        """Identify risks in the application."""
        # Experience mismatch
        min_exp = job.get("min_experience_years")
        if min_exp and experience_years and experience_years < min_exp:
            report.issues.append(
                f"Requires {min_exp}+ years, candidate has {experience_years}"
            )

        # Low evidence alignment
        if report.evidence_alignment < 50:
            report.issues.append(
                "Low alignment between resume and candidate skills"
            )

        # ATS issues
        if report.ats_compatibility < 60:
            report.issues.append("Resume may have ATS compatibility issues")

    def _assess_strengths(
        self, report: QualityReport, job: Dict, resume_text: str
    ) -> None:
        """Identify strengths in the application."""
        if report.requirement_coverage >= 80:
            report.strengths.append("Strong requirement coverage")

        if report.evidence_alignment >= 80:
            report.strengths.append("Resume well-aligned with actual skills")

        if report.ats_compatibility >= 80:
            report.strengths.append("Good ATS compatibility")

    def _get_recommendation(self, report: QualityReport) -> str:
        """Get application recommendation."""
        if report.overall_score >= 80 and not report.issues:
            return "apply"
        elif report.overall_score >= 60:
            return "review"
        else:
            return "do_not_apply"

    def _get_risk_level(self, report: QualityReport) -> str:
        """Get risk level."""
        if len(report.issues) == 0:
            return "low"
        elif len(report.issues) <= 2:
            return "medium"
        else:
            return "high"
