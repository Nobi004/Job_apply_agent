"""Base ATS Adapter — abstract interface for ATS form parsing.

All ATS adapters inherit from this class and implement
get_form_fields() to extract application form structure.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class FormField:
    """A single field in an ATS application form."""

    name: str
    label: str
    field_type: str  # text, textarea, select, checkbox, file, radio, email, phone, url
    required: bool = False
    options: List[str] = field(default_factory=list)  # For select/radio
    placeholder: str = ""
    category: str = "unknown"  # personal, experience, skills, education, legal, custom
    help_text: str = ""
    max_length: Optional[int] = None

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "label": self.label,
            "field_type": self.field_type,
            "required": self.required,
            "options": self.options,
            "placeholder": self.placeholder,
            "category": self.category,
            "help_text": self.help_text,
            "max_length": self.max_length,
        }


@dataclass
class FormSchema:
    """Structured representation of an ATS application form."""

    fields: List[FormField] = field(default_factory=list)
    ats_type: str = ""
    job_url: str = ""
    form_url: str = ""

    @property
    def field_count(self) -> int:
        return len(self.fields)

    @property
    def required_count(self) -> int:
        return sum(1 for f in self.fields if f.required)

    def get_fields_by_category(self, category: str) -> List[FormField]:
        return [f for f in self.fields if f.category == category]

    def to_dict(self) -> dict:
        return {
            "ats_type": self.ats_type,
            "job_url": self.job_url,
            "form_url": self.form_url,
            "field_count": self.field_count,
            "required_count": self.required_count,
            "fields": [f.to_dict() for f in self.fields],
        }


class BaseATSAdapter(ABC):
    """Abstract base class for ATS adapters."""

    ats_type: str = "unknown"

    @abstractmethod
    def get_form_fields(self, html: str) -> FormSchema:
        """
        Parse HTML and extract form fields.

        Args:
            html: The HTML content of the application page.

        Returns:
            FormSchema with all detected fields.
        """
        pass

    def categorize_field(self, name: str, label: str) -> str:
        """Categorize a form field based on its name/label.

        Override in subclasses for ATS-specific heuristics.
        """
        name_lower = name.lower()
        label_lower = label.lower()
        combined = f"{name_lower} {label_lower}"

        # Personal info
        if any(
            kw in combined
            for kw in [
                "first name",
                "last name",
                "full name",
                "email",
                "phone",
                "address",
                "city",
                "state",
                "zip",
                "country",
            ]
        ):
            return "personal"

        # Experience
        if any(
            kw in combined
            for kw in [
                "experience",
                "years",
                "current company",
                "current title",
                "linkedin",
                "portfolio",
            ]
        ):
            return "experience"

        # Skills
        if any(
            kw in combined
            for kw in [
                "skill",
                "technology",
                "programming",
                "language",
            ]
        ):
            return "skills"

        # Education
        if any(
            kw in combined
            for kw in [
                "education",
                "degree",
                "university",
                "school",
                "gpa",
                "graduation",
            ]
        ):
            return "education"

        # Legal / work authorization
        if any(
            kw in combined
            for kw in [
                "authorized",
                "sponsorship",
                "visa",
                "work permit",
                "legal",
                "citizenship",
                "discrimination",
                "disability",
                "veteran",
                "equal",
                "gender",
                "race",
            ]
        ):
            return "legal"

        # Documents
        if any(
            kw in combined
            for kw in [
                "resume",
                "cv",
                "cover letter",
                "upload",
                "file",
                "document",
                "attachment",
            ]
        ):
            return "documents"

        return "custom"
