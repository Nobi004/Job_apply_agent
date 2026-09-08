"""Question Answer Engine — generate answers for ATS form fields.

Combines EvidenceStore lookups for factual fields with
LLM generation for open-ended questions.
"""

from typing import List, Optional

from ...candidate.evidence_store import EvidenceStore
from ...candidate.truth_layer import TruthLevel
from .categorizer import QuestionCategorizer

# Mapping of common ATS field names → evidence paths
FIELD_EVIDENCE_MAP = {
    # Personal
    "first_name": ("profile", "name"),
    "last_name": ("profile", "name"),
    "full_name": ("profile", "name"),
    "email": ("profile", "email"),
    "phone": ("profile", "phone"),
    "location": ("profile", "location"),
    "city": ("profile", "location"),
    "linkedin": ("profile", "linkedin_url"),
    "github": ("profile", "github_url"),
    "website": ("profile", "portfolio_url"),
    # Experience
    "years_experience": ("profile", "years_experience"),
    "current_company": ("experiences", "current", "company"),
    "current_title": ("profile", "title"),
    "experience_level": ("profile", "years_experience"),
    # Skills
    "skills": ("skills", "names"),
    "programming_languages": ("skills", "by_category", "programming"),
    "technologies": ("skills", "by_category", "technical"),
}

# Common salary/compensation fields
SALARY_FIELDS = {
    "salary",
    "expected_salary",
    "salary_expectation",
    "compensation",
    "desired_salary",
    "pay_expectation",
}


class AnswerResult:
    """Result of answering a single form field."""

    def __init__(
        self,
        field_name: str,
        answer: str,
        source: str = "unknown",
        confidence: float = 0.0,
        truth_level: TruthLevel = TruthLevel.UNSUPPORTED,
        needs_human: bool = False,
        notes: str = "",
    ):
        self.field_name = field_name
        self.answer = answer
        self.source = source  # "evidence", "rule", "llm", "human"
        self.confidence = confidence
        self.truth_level = truth_level
        self.needs_human = needs_human
        self.notes = notes

    def to_dict(self) -> dict:
        return {
            "field_name": self.field_name,
            "answer": self.answer,
            "source": self.source,
            "confidence": round(self.confidence, 2),
            "truth_level": self.truth_level,
            "needs_human": self.needs_human,
            "notes": self.notes,
        }


class QuestionAnswerEngine:
    """Generates answers for ATS application form fields."""

    def __init__(self, evidence_store: EvidenceStore, candidate_email: str):
        """
        Args:
            evidence_store: EvidenceStore instance for looking up candidate data.
            candidate_email: Email to identify the candidate.
        """
        self.store = evidence_store
        self.email = candidate_email
        self.categorizer = QuestionCategorizer()
        self._profile = None
        self._skills = None
        self._experiences = None

    def _load_evidence(self):
        """Lazy-load candidate evidence from store."""
        if self._profile is not None:
            return

        self._profile = self.store.get_profile(self.email)
        if not self._profile:
            self._skills = []
            self._experiences = []
            return

        self._skills = self.store.get_skills(self._profile.id)
        self._experiences = self.store.get_experiences(self._profile.id)

    def answer_field(self, field: dict) -> AnswerResult:
        """
        Generate an answer for a single form field.

        Args:
            field: Dict with name, label, field_type, category, required.

        Returns:
            AnswerResult with answer text and metadata.
        """
        self._load_evidence()

        name = field.get("name", "")
        label = field.get("label", "")
        field_type = field.get("field_type", "text")
        category = field.get("category", "unknown")

        # Skip file uploads (handled separately)
        if field_type == "file":
            return AnswerResult(
                field_name=name,
                answer="",
                source="skip",
                notes="File upload — handle separately",
            )

        # Skip hidden fields
        if field_type == "hidden":
            return AnswerResult(
                field_name=name,
                answer="",
                source="skip",
                notes="Hidden field",
            )

        # Try evidence-based answer first
        if category in ("personal", "experience", "skills", "education"):
            result = self._answer_from_evidence(name, label, category)
            if result and result.answer:
                return result

        # Apply rules for known field patterns
        result = self._answer_by_rules(name, label, field_type)
        if result and result.answer:
            return result

        # Flag for human input
        return AnswerResult(
            field_name=name,
            answer="",
            source="human",
            confidence=0.0,
            needs_human=True,
            notes=f"No evidence or rule for: {label or name}",
        )

    def answer_fields(self, fields: List[dict]) -> List[AnswerResult]:
        """Answer a batch of form fields."""
        return [self.answer_field(f) for f in fields]

    def _answer_from_evidence(self, name: str, label: str, category: str) -> Optional[AnswerResult]:
        """Try to answer from EvidenceStore."""
        if not self._profile:
            return None

        name_lower = name.lower()

        # Personal info
        if category == "personal":
            if any(kw in name_lower for kw in ["first", "fname"]):
                full_name = self._profile.name or ""
                first = full_name.split()[0] if full_name else ""
                return AnswerResult(
                    field_name=name,
                    answer=first,
                    source="evidence",
                    confidence=0.95,
                    truth_level=TruthLevel.VERIFIED,
                )
            if any(kw in name_lower for kw in ["last", "lname"]):
                full_name = self._profile.name or ""
                parts = full_name.split()
                last = parts[-1] if len(parts) > 1 else ""
                return AnswerResult(
                    field_name=name,
                    answer=last,
                    source="evidence",
                    confidence=0.95,
                    truth_level=TruthLevel.VERIFIED,
                )
            if "full" in name_lower or "name" in name_lower:
                return AnswerResult(
                    field_name=name,
                    answer=self._profile.name or "",
                    source="evidence",
                    confidence=0.95,
                    truth_level=TruthLevel.VERIFIED,
                )
            if "email" in name_lower:
                return AnswerResult(
                    field_name=name,
                    answer=self._profile.email or "",
                    source="evidence",
                    confidence=0.99,
                    truth_level=TruthLevel.VERIFIED,
                )
            if "phone" in name_lower:
                return AnswerResult(
                    field_name=name,
                    answer=self._profile.phone or "",
                    source="evidence",
                    confidence=0.95,
                    truth_level=TruthLevel.VERIFIED,
                )
            if "location" in name_lower or "city" in name_lower:
                return AnswerResult(
                    field_name=name,
                    answer=self._profile.location or "",
                    source="evidence",
                    confidence=0.9,
                    truth_level=TruthLevel.VERIFIED,
                )
            if "linkedin" in name_lower:
                return AnswerResult(
                    field_name=name,
                    answer=self._profile.linkedin_url or "",
                    source="evidence",
                    confidence=0.95,
                    truth_level=TruthLevel.VERIFIED,
                )

        # Experience
        if category == "experience":
            if "year" in name_lower:
                years = self._profile.years_experience or ""
                return AnswerResult(
                    field_name=name,
                    answer=str(years),
                    source="evidence",
                    confidence=0.85,
                    truth_level=TruthLevel.USER_PROVIDED,
                )
            if "current" in name_lower and "company" in name_lower:
                if self._experiences:
                    current = next(
                        (e for e in self._experiences if e.is_current),
                        self._experiences[0],
                    )
                    return AnswerResult(
                        field_name=name,
                        answer=current.company or "",
                        source="evidence",
                        confidence=0.9,
                        truth_level=TruthLevel.VERIFIED,
                    )
            if "current" in name_lower and ("title" in name_lower or "role" in name_lower):
                return AnswerResult(
                    field_name=name,
                    answer=self._profile.title or "",
                    source="evidence",
                    confidence=0.9,
                    truth_level=TruthLevel.VERIFIED,
                )

        # Skills
        if category == "skills":
            if "skill" in name_lower or "programming" in name_lower:
                skill_names = [s.name for s in (self._skills or [])]
                return AnswerResult(
                    field_name=name,
                    answer=", ".join(skill_names),
                    source="evidence",
                    confidence=0.9,
                    truth_level=TruthLevel.VERIFIED,
                )

        return None

    def _answer_by_rules(self, name: str, label: str, field_type: str) -> Optional[AnswerResult]:
        """Answer using pattern-matching rules."""
        name_lower = name.lower()
        label_lower = label.lower()
        combined = f"{name_lower} {label_lower}"

        # Work authorization questions
        if any(
            kw in combined
            for kw in [
                "authorized",
                "right to work",
                "legally authorized",
            ]
        ):
            return AnswerResult(
                field_name=name,
                answer="No",
                source="rule",
                confidence=0.85,
                truth_level=TruthLevel.USER_PROVIDED,  # type: ignore[arg-type]
                notes="Candidate requires sponsorship",
            )

        if any(
            kw in combined
            for kw in [
                "sponsorship",
                "visa",
                "require sponse",
            ]
        ):
            return AnswerResult(
                field_name=name,
                answer="Yes",
                source="rule",
                confidence=0.9,
                truth_level=TruthLevel.USER_PROVIDED,  # type: ignore[arg-type]
                notes="Candidate requires visa sponsorship",
            )

        # Willing to relocate
        if "relocat" in combined:
            return AnswerResult(
                field_name=name,
                answer="Yes",
                source="rule",
                confidence=0.8,
                truth_level=TruthLevel.USER_PROVIDED,  # type: ignore[arg-type]
            )

        # How did you hear / referral
        if any(
            kw in combined
            for kw in [
                "how did you",
                "referral",
                "how did you hear",
            ]
        ):
            return AnswerResult(
                field_name=name,
                answer="Online job posting",
                source="rule",
                confidence=0.7,
                truth_level=TruthLevel.INFERRED,  # type: ignore[arg-type]
            )

        return None

    def get_unsupported_fields(self, fields: List[dict]) -> List[dict]:
        """Return fields that need human input."""
        results = self.answer_fields(fields)
        unsupported = []
        for field, result in zip(fields, results):
            if result.needs_human:
                unsupported.append(
                    {
                        "field": field,
                        "reason": result.notes,
                    }
                )
        return unsupported
