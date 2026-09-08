"""Screening Pipeline.

Unified pipeline for answering ATS screening questions.
Orchestrates categorizer + evidence rules + AI fallback.
"""

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Common yes/no question patterns with rule-based answers
YES_NO_RULES: Dict[str, Dict[str, Any]] = {
    "sponsorship": {
        "keywords": ["sponsorship", "visa sponsorship", "require sponsorship", "need sponsorship"],
        "answer_yes": False,
        "answer_no": True,
    },
    "relocation": {
        "keywords": ["relocate", "relocation", "willing to relocate", "open to relocation"],
        "answer_yes": True,
        "answer_no": True,
    },
    "remote": {
        "keywords": ["remote work", "work remotely", "remote only"],
        "answer_yes": True,
        "answer_no": False,
    },
}

# Personal info field mappings
PERSONAL_FIELDS = {
    "first_name": "first_name",
    "last_name": "last_name",
    "full_name": "full_name",
    "email": "email",
    "phone": "phone",
    "location": "location",
    "city": "location",
    "linkedin": "linkedin",
    "github": "github",
    "website": "website",
}


@dataclass
class ScreeningAnswer:
    """Answer to a single screening question."""

    field_name: str
    answer: str
    source: str = "unknown"  # evidence, rule, ai, human
    confidence: float = 0.0
    needs_human: bool = False
    notes: str = ""

    def to_dict(self) -> dict:
        return {
            "field_name": self.field_name,
            "answer": self.answer,
            "source": self.source,
            "confidence": self.confidence,
            "needs_human": self.needs_human,
            "notes": self.notes,
        }


@dataclass
class ScreeningResult:
    """Result of answering all screening questions."""

    answers: Dict[str, str] = field(default_factory=dict)
    detailed_answers: List[ScreeningAnswer] = field(default_factory=list)
    flags: List[str] = field(default_factory=list)
    total_fields: int = 0
    answered_fields: int = 0
    human_required: int = 0

    @property
    def coverage(self) -> float:
        if self.total_fields == 0:
            return 0.0
        return self.answered_fields / self.total_fields

    def to_dict(self) -> dict:
        return {
            "answers": self.answers,
            "flags": self.flags,
            "total_fields": self.total_fields,
            "answered_fields": self.answered_fields,
            "human_required": self.human_required,
            "coverage": self.coverage,
        }


class ScreeningPipeline:
    """Unified screening question answering pipeline."""

    def __init__(self, candidate_data: Optional[Dict[str, Any]] = None):
        """Initialize with candidate data for evidence lookups.

        Args:
            candidate_data: Dict with profile, skills, experiences sections.
        """
        self._data = candidate_data or {}

    def answer_all(
        self,
        fields: List[Dict[str, str]],
        job: Optional[Dict[str, Any]] = None,
    ) -> ScreeningResult:
        """Answer all screening questions for a job application.

        Args:
            fields: List of field dicts with 'name', 'label', 'type', 'required'.
            job: Job context for contextual answers.

        Returns:
            ScreeningResult with all answers.
        """
        result = ScreeningResult(total_fields=len(fields))

        for field_def in fields:
            field_name = field_def.get("name", "")
            field_label = field_def.get("label", field_name)
            field_type = field_def.get("type", "text")

            answer = self._answer_field(field_name, field_label, field_type, job)
            result.detailed_answers.append(answer)

            if answer.answer:
                result.answers[field_name] = answer.answer
                result.answered_fields += 1

            if answer.needs_human:
                result.flags.append(f"Needs human input: {field_label}")
                result.human_required += 1

        return result

    def _answer_field(
        self,
        field_name: str,
        field_label: str,
        field_type: str,
        job: Optional[Dict[str, Any]],
    ) -> ScreeningAnswer:
        """Route a single field to the appropriate answer engine."""
        name_lower = field_name.lower()
        label_lower = field_label.lower()

        # Try personal info lookup
        if name_lower in PERSONAL_FIELDS:
            return self._answer_personal(field_name, PERSONAL_FIELDS[name_lower])

        # Try yes/no rules
        if field_type == "yes_no" or self._is_yes_no_field(label_lower):
            return self._answer_yes_no(field_name, label_lower)

        # Try experience lookup
        if self._is_experience_field(label_lower):
            return self._answer_experience(field_name, label_lower)

        # Try skills lookup
        if self._is_skills_field(label_lower):
            return self._answer_skills(field_name)

        # Flag for human input
        return ScreeningAnswer(
            field_name=field_name,
            answer="",
            source="human",
            confidence=0.0,
            needs_human=True,
            notes=f"Field '{field_label}' requires manual input",
        )

    def _answer_personal(self, field_name: str, data_key: str) -> ScreeningAnswer:
        """Answer from personal info."""
        profile = self._data.get("profile", {})
        value = profile.get(data_key, "")
        if isinstance(value, str):
            value = value.strip()
        return ScreeningAnswer(
            field_name=field_name,
            answer=str(value) if value else "",
            source="evidence",
            confidence=1.0 if value else 0.0,
        )

    def _answer_yes_no(self, field_name: str, label: str) -> ScreeningAnswer:
        """Answer yes/no questions using rules."""
        for rule_key, rule in YES_NO_RULES.items():
            if any(kw in label for kw in rule["keywords"]):
                if rule_key == "sponsorship":
                    prefs = self._data.get("preferences", {})
                    needs = prefs.get("requires_sponsorship", True)
                    answer = "Yes" if needs else "No"
                    return ScreeningAnswer(
                        field_name=field_name,
                        answer=answer,
                        source="rule",
                        confidence=0.9,
                    )
                if rule_key == "relocation":
                    answer = "Yes" if rule["answer_yes"] else "No"
                    return ScreeningAnswer(
                        field_name=field_name,
                        answer=answer,
                        source="rule",
                        confidence=0.7,
                    )
                if rule_key == "remote":
                    prefs = self._data.get("preferences", {})
                    remote_only = prefs.get("remote_only", False)
                    answer = "Yes" if remote_only else "Open to on-site"
                    return ScreeningAnswer(
                        field_name=field_name,
                        answer=answer,
                        source="rule",
                        confidence=0.8,
                    )

        return ScreeningAnswer(
            field_name=field_name,
            answer="",
            source="human",
            needs_human=True,
            notes=f"Yes/no question '{label}' has no matching rule",
        )

    def _is_yes_no_field(self, label: str) -> bool:
        yes_no_patterns = ["are you", "do you", "can you", "will you", "have you", "are you authorized"]
        return any(p in label for p in yes_no_patterns)

    def _is_experience_field(self, label: str) -> bool:
        exp_patterns = ["years of experience", "years experience", "how many years", "experience level"]
        return any(p in label for p in exp_patterns)

    def _answer_experience(self, field_name: str, label: str) -> ScreeningAnswer:
        profile = self._data.get("profile", {})
        years = profile.get("years_experience", "")
        return ScreeningAnswer(
            field_name=field_name,
            answer=str(years) if years else "",
            source="evidence",
            confidence=0.8 if years else 0.0,
        )

    def _is_skills_field(self, label: str) -> bool:
        skill_patterns = ["skills", "programming languages", "technologies", "frameworks"]
        return any(p in label for p in skill_patterns)

    def _answer_skills(self, field_name: str) -> ScreeningAnswer:
        skills = self._data.get("skills", [])
        if isinstance(skills, list):
            skill_names = []
            for s in skills:
                if isinstance(s, dict):
                    items = s.get("items", "")
                    skill_names.extend([i.strip() for i in items.split(",") if i.strip()])
                elif isinstance(s, str):
                    skill_names.append(s)
            return ScreeningAnswer(
                field_name=field_name,
                answer=", ".join(skill_names[:20]),
                source="evidence",
                confidence=0.9 if skill_names else 0.0,
            )
        return ScreeningAnswer(
            field_name=field_name,
            answer=str(skills) if skills else "",
            source="evidence",
            confidence=0.5,
        )
