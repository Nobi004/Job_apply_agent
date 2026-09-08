"""Question Categorizer — classify ATS form fields into categories.

Enhances the base categorization from ATS adapters with deeper
keyword analysis and common ATS question pattern matching.
"""

import re
from typing import Dict

# Common ATS question patterns → category
QUESTION_PATTERNS = {
    "personal": [
        r"first.?name",
        r"last.?name",
        r"full.?name",
        r"email",
        r"phone",
        r"mobile",
        r"address",
        r"city",
        r"state",
        r"zip.?code",
        r"postal",
        r"country",
        r"nationality",
        r"date.?of.?birth",
        r"linkedin",
        r"portfolio",
        r"website",
        r"github",
    ],
    "experience": [
        r"years?.?of.?experience",
        r"current.?company",
        r"current.?title",
        r"previous.?company",
        r"previous.?role",
        r"work.?history",
        r"employment",
        r"salary",
        r"compensation",
        r"expected.?salary",
        r"start.?date",
        r"available.?date",
        r"notice.?period",
    ],
    "skills": [
        r"skill",
        r"programming.?language",
        r"technology",
        r"framework",
        r"tool",
        r"proficiency",
        r"expertise",
        r"technical",
    ],
    "education": [
        r"degree",
        r"university",
        r"college",
        r"school",
        r"gpa",
        r"grade",
        r"graduation",
        r"major",
        r"field.?of.?study",
        r"education.?level",
    ],
    "legal": [
        r"authorized",
        r"authorization",
        r"sponsorship",
        r"visa",
        r"work.?permit",
        r"legal",
        r"citizenship",
        r"right.?to.?work",
        r"discrimination",
        r"disability",
        r"veteran",
        r"equal.?opportunity",
        r"gender",
        r"race",
        r"ethnicity",
        r"age",
        r"background.?check",
        r"drug.?test",
    ],
    "documents": [
        r"resume",
        r"cv",
        r"cover.?letter",
        r"upload",
        r"file",
        r"document",
        r"attachment",
        r"portfolio.?file",
    ],
    "custom": [
        r"why.?do.?you",
        r"why.?are.?you",
        r"tell.?us",
        r"describe",
        r"additional.?information",
        r"other.?information",
        r"how.?did.?you",
        r"referral",
        r"how.?did.?you.?hear",
        r"anything.?else",
        r"question.?for",
    ],
}


class QuestionCategorizer:
    """Categorizes ATS form questions into semantic categories."""

    def __init__(self):
        self._compiled = {}
        for category, patterns in QUESTION_PATTERNS.items():
            self._compiled[category] = [re.compile(p, re.IGNORECASE) for p in patterns]

    def categorize(self, field_name: str, field_label: str = "") -> str:
        """
        Categorize a form field based on name and label.

        Args:
            field_name: The HTML field name/id.
            field_label: The visible label text.

        Returns:
            Category string: personal, experience, skills, education,
                           legal, documents, custom, or unknown.
        """
        combined = f"{field_name} {field_label}".lower()

        # Score each category
        scores = {}
        for category, patterns in self._compiled.items():
            matches = sum(1 for p in patterns if p.search(combined))
            if matches > 0:
                scores[category] = matches

        if not scores:
            return "unknown"

        return str(max(scores, key=scores.get))  # type: ignore[arg-type]

    def categorize_batch(self, fields: list) -> Dict[str, str]:
        """
        Categorize a batch of fields.

        Args:
            fields: List of dicts with 'name' and 'label' keys.

        Returns:
            Dict mapping field_name → category.
        """
        result = {}
        for field in fields:
            name = field.get("name", "")
            label = field.get("label", "")
            result[name] = self.categorize(name, label)
        return result

    def get_fields_needing_llm(self, fields: list) -> list:
        """
        Identify fields that likely need LLM generation (open-ended).

        Returns fields in 'custom' category that are textareas
        or long text inputs.
        """
        needing_llm = []
        for field in fields:
            category = field.get("category", "unknown")
            field_type = field.get("field_type", "text")

            if category == "custom" and field_type in ("textarea", "text"):
                needing_llm.append(field)

        return needing_llm

    def get_fields_from_evidence(self, fields: list) -> list:
        """
        Identify fields that can be answered from EvidenceStore.

        Returns fields in personal, experience, skills, education categories.
        """
        evidence_categories = {"personal", "experience", "skills", "education"}
        return [f for f in fields if f.get("category", "unknown") in evidence_categories]
