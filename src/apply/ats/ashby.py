"""Ashby ATS Adapter."""

import re
from typing import List

from .base import BaseATSAdapter, FormField, FormSchema


class AshbyAdapter(BaseATSAdapter):
    ats_type = "ashby"

    def get_form_fields(self, html: str) -> FormSchema:
        fields = []
        fields.extend(self._extract_inputs(html))
        fields.extend(self._extract_selects(html))
        fields.extend(self._extract_textareas(html))
        fields.extend(self._extract_file_uploads(html))

        seen = set()
        unique = []
        for f in fields:
            if f.name not in seen:
                seen.add(f.name)
                unique.append(f)
        return FormSchema(fields=unique, ats_type=self.ats_type)

    def _extract_inputs(self, html: str) -> List[FormField]:
        fields = []
        label_map = {}
        for m in re.finditer(r'<label[^>]*?for="([^"]*)"[^>]*?>(.*?)</label>', html, re.I | re.S):
            label_map[m.group(1)] = re.sub(r"<[^>]+>", "", m.group(2)).strip()

        for m in re.finditer(r'<input[^>]*?(?:name|id|data-automation-id)="([^"]*)"[^>]*?>', html, re.I):
            name = m.group(1)
            if not name or name.startswith("_"):
                continue
            tag = m.group(0)
            if 'type="file"' in tag or "type='file'" in tag:
                continue
            if 'type="hidden"' in tag:
                continue

            field_type = "text"
            for t, p in [
                ("email", "email"),
                ("phone", "tel"),
                ("url", "url"),
                ("number", "number"),
                ("checkbox", "checkbox"),
            ]:
                if f'type="{p}"' in tag:
                    field_type = t
                    break

            required = "required" in tag
            label = label_map.get(name, self._fmt(name))
            cat = self.categorize_field(name, label)
            fields.append(FormField(name=name, label=label, field_type=field_type, required=required, category=cat))
        return fields

    def _extract_selects(self, html: str) -> List[FormField]:
        fields = []
        for m in re.finditer(r'<select[^>]*?(?:name|id)="([^"]*)"[^>]*?>(.*?)</select>', html, re.I | re.S):
            name, opts_html = m.group(1), m.group(2)
            opts = re.findall(r'<option[^>]*?value="([^"]*)"', opts_html, re.I)
            opts = [o for o in opts if o]
            label = self._fmt(name)
            cat = self.categorize_field(name, label)
            req = "required" in self._ctx(html, name)
            fields.append(
                FormField(name=name, label=label, field_type="select", required=req, options=opts, category=cat)
            )
        return fields

    def _extract_textareas(self, html: str) -> List[FormField]:
        fields = []
        for m in re.finditer(r'<textarea[^>]*?(?:name|id)="([^"]*)"', html, re.I):
            name = m.group(1)
            label = self._fmt(name)
            cat = self.categorize_field(name, label)
            req = "required" in self._ctx(html, name)
            fields.append(FormField(name=name, label=label, field_type="textarea", required=req, category=cat))
        return fields

    def _extract_file_uploads(self, html: str) -> List[FormField]:
        fields = []
        for m in re.finditer(r'<input[^>]*?type="file"[^>]*?>', html, re.I):
            tag = m.group(0)
            nm = re.search(r'(?:name|id)="([^"]*)"', tag, re.I)
            if not nm:
                continue
            name = nm.group(1)
            fields.append(
                FormField(
                    name=name,
                    label=self._fmt(name),
                    field_type="file",
                    required="required" in tag,
                    category="documents",
                )
            )
        return fields

    def _ctx(self, html: str, name: str) -> str:
        idx = html.find(name)
        if idx == -1:
            return ""
        return html[max(0, idx - 200) : min(len(html), idx + 200)]

    def _fmt(self, name: str) -> str:
        return name.replace("_", " ").replace("-", " ").title()
