"""Resume parsing — cloud LLM first, local regex fallback. Mirrors jd_parser."""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List

logger = logging.getLogger(__name__)

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"\+?[\d][\d\s().-]{7,}[\d]")
SECTION_RE = re.compile(r"^(skills|experience|education|projects|summary|contact)\b\s*:?\s*(.*)$", re.IGNORECASE)
SKILL_SPLIT_RE = re.compile(r"[,•\-–·|/\n]+")


def _empty_parsed(source: str) -> Dict[str, Any]:
    return {
        "contact": {},
        "summary": "",
        "skills": [],
        "experience": [],
        "education": [],
        "projects": [],
        "parse_source": source,
    }


def _parse_local(text: str) -> Dict[str, Any]:
    """Regex/heuristic extraction. Lower fidelity, always available."""
    result = _empty_parsed("local")
    email = EMAIL_RE.search(text)
    if email:
        result["contact"]["email"] = email.group(0)
    phone = next((match for match in PHONE_RE.finditer(text)
                  if 10 <= len(re.sub(r'\D', '', match.group(0))) <= 15
                  and not re.fullmatch(r'\d{4}\s*[-–]\s*\d{4}', match.group(0).strip())), None)
    if phone:
        result["contact"]["phone"] = phone.group(0).strip()
    lines = [ln.strip() for ln in text.splitlines()]
    if lines:
        result["contact"]["name"] = lines[0][:200]
    section = None
    skills: List[str] = []
    for raw_line in lines[1:]:
        line = raw_line
        header = SECTION_RE.match(line)
        if header:
            section = header.group(1).lower()
            # Header and content may share a line ("Skills: Python, SQL").
            line = header.group(2).strip()
            if not line:
                continue
        if section == "skills" and line:
            skills.extend(s.strip() for s in SKILL_SPLIT_RE.split(line) if s.strip())
        elif section == "summary" and line and not result["summary"]:
            result["summary"] = line[:2000]
    seen, unique_skills = set(), []
    for skill in skills:
        key = skill.lower()
        if key and key not in seen:
            seen.add(key)
            unique_skills.append(skill)
    result["skills"] = unique_skills[:100]
    return result


def _parse_llm(text: str, llm_client) -> Dict[str, Any]:
    """LLM extraction into the parsed schema. Raises on any failure."""
    prompt = (
        "Extract structured data from this resume. Return ONLY valid JSON with keys: "
        "contact {name, email, phone, location}, summary (string), "
        "skills (list of strings), experience (list of {title, company, "
        "start_date, end_date, description}), education (list of "
        "{institution, degree, field, graduation_year}), projects (list of "
        "{name, description}).\n\nResume:\n" + text[:6000]
    )
    response = llm_client.generate(prompt, temperature=0.1)
    content = response.content if hasattr(response, "content") else response
    data = json.loads(content)
    parsed = _empty_parsed("llm")
    parsed["contact"] = data.get("contact", {}) or {}
    parsed["summary"] = data.get("summary", "") or ""
    parsed["skills"] = [s for s in data.get("skills", []) if isinstance(s, str)][:100]
    parsed["experience"] = data.get("experience", []) or []
    parsed["education"] = data.get("education", []) or []
    parsed["projects"] = data.get("projects", []) or []
    return parsed


def parse_resume_text(text: str, engine: str = "auto", llm_client=None) -> Dict[str, Any]:
    """Parse resume text. engine=auto tries LLM (if client given) then regex.

    Never raises on bad input shape — falls back to local, then empty.
    """
    if engine == "auto" and llm_client is not None:
        try:
            return _parse_llm(text, llm_client)
        except Exception as e:
            logger.warning("LLM resume parsing failed, using fallback: %s", e)
    elif engine not in ("auto", "local"):
        raise ValueError(f"unknown parse engine: {engine}")
    try:
        return _parse_local(text)
    except Exception as e:
        logger.warning("Local resume parsing failed: %s", e)
        return _empty_parsed("local")
