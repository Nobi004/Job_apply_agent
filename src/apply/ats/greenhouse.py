"""Greenhouse ATS Adapter.

Parses Greenhouse job posting pages to extract application form fields.
Greenhouse forms typically use specific CSS classes and data attributes.
"""

import re
from typing import List

from .base import BaseATSAdapter, FormField, FormSchema


class GreenhouseAdapter(BaseATSAdapter):
    """Adapter for Greenhouse ATS application forms."""

    ats_type = "greenhouse"

    def get_form_fields(self, html: str) -> FormSchema:
        """Parse Greenhouse HTML and extract form fields."""
        fields = []

        # Greenhouse uses specific patterns for form fields
        # Look for input, select, textarea elements
        fields.extend(self._extract_inputs(html))
        fields.extend(self._extract_selects(html))
        fields.extend(self._extract_textareas(html))
        fields.extend(self._extract_file_uploads(html))

        # Deduplicate by name
        seen = set()
        unique_fields = []
        for f in fields:
            if f.name not in seen:
                seen.add(f.name)
                unique_fields.append(f)

        return FormSchema(
            fields=unique_fields,
            ats_type=self.ats_type,
        )

    def _extract_inputs(self, html: str) -> List[FormField]:
        """Extract input fields from Greenhouse HTML."""
        fields = []

        # Pattern for <input> tags with various attributes
        input_pattern = re.compile(
            r'<input[^>]*?(?:name|id|data-field)="([^"]*)"[^>]*?',
            re.IGNORECASE | re.DOTALL,
        )

        # Also catch label associations
        label_pattern = re.compile(
            r'<label[^>]*?for="([^"]*)"[^>]*?>(.*?)</label>',
            re.IGNORECASE | re.DOTALL,
        )

        # Build label map
        labels = {}
        for match in label_pattern.finditer(html):
            field_id = match.group(1)
            label_text = re.sub(r"<[^>]+>", "", match.group(2)).strip()
            labels[field_id] = label_text

        # Extract input fields
        for match in input_pattern.finditer(html):
            name = match.group(1)
            if not name or name.startswith("_"):
                continue

            # Skip file inputs — handled by _extract_file_uploads
            context = self._get_context(html, name)
            if 'type="file"' in context or "type='file'" in context:
                continue

            # Determine type from surrounding HTML
            field_type = self._get_input_type(html, name)
            required = "required" in context

            label = labels.get(name, self._format_label(name))
            category = self.categorize_field(name, label)

            fields.append(
                FormField(
                    name=name,
                    label=label,
                    field_type=field_type,
                    required=required,
                    category=category,
                )
            )

        return fields

    def _extract_selects(self, html: str) -> List[FormField]:
        """Extract select/dropdown fields."""
        fields = []
        select_pattern = re.compile(
            r'<select[^>]*?(?:name|id)="([^"]*)"[^>]*?>(.*?)</select>',
            re.IGNORECASE | re.DOTALL,
        )

        for match in select_pattern.finditer(html):
            name = match.group(1)
            options_html = match.group(2)

            options = re.findall(r'<option[^>]*?value="([^"]*)"', options_html, re.IGNORECASE)
            options = [o for o in options if o and o != ""]

            label = self._format_label(name)
            category = self.categorize_field(name, label)
            required = "required" in self._get_context(html, name)

            fields.append(
                FormField(
                    name=name,
                    label=label,
                    field_type="select",
                    required=required,
                    options=options,
                    category=category,
                )
            )

        return fields

    def _extract_textareas(self, html: str) -> List[FormField]:
        """Extract textarea fields."""
        fields = []
        textarea_pattern = re.compile(
            r'<textarea[^>]*?(?:name|id)="([^"]*)"[^>]*?>',
            re.IGNORECASE,
        )

        for match in textarea_pattern.finditer(html):
            name = match.group(1)
            label = self._format_label(name)
            category = self.categorize_field(name, label)
            required = "required" in self._get_context(html, name)

            fields.append(
                FormField(
                    name=name,
                    label=label,
                    field_type="textarea",
                    required=required,
                    category=category,
                )
            )

        return fields

    def _extract_file_uploads(self, html: str) -> List[FormField]:
        """Extract file upload fields."""
        fields = []
        # Match any input that has type="file" anywhere in the tag
        file_pattern = re.compile(
            r'<input[^>]*?type="file"[^>]*?>',
            re.IGNORECASE,
        )

        for match in file_pattern.finditer(html):
            tag = match.group(0)
            name_match = re.search(r'(?:name|id)="([^"]*)"', tag, re.IGNORECASE)
            if not name_match:
                continue
            name = name_match.group(1)
            label = self._format_label(name)
            required = "required" in tag

            fields.append(
                FormField(
                    name=name,
                    label=label,
                    field_type="file",
                    required=required,
                    category="documents",
                )
            )

        return fields

    def _get_input_type(self, html: str, name: str) -> str:
        """Determine input type from context."""
        context = self._get_context(html, name)

        if 'type="email"' in context or "type='email'" in context:
            return "email"
        if 'type="tel"' in context or "type='tel'" in context:
            return "phone"
        if 'type="url"' in context or "type='url'" in context:
            return "url"
        if 'type="number"' in context or "type='number'" in context:
            return "number"
        if 'type="checkbox"' in context:
            return "checkbox"
        if 'type="radio"' in context:
            return "radio"
        if 'type="hidden"' in context:
            return "hidden"
        return "text"

    def _get_context(self, html: str, name: str) -> str:
        """Get surrounding HTML context for a field."""
        idx = html.find(name)
        if idx == -1:
            return ""
        start = max(0, idx - 200)
        end = min(len(html), idx + 200)
        return html[start:end]

    def _format_label(self, name: str) -> str:
        """Convert field name to human-readable label."""
        return name.replace("_", " ").replace("-", " ").title()
