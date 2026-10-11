"""AI-powered ATS Resume Scanner.

Mimics real ATS parsing to score resumes before submission.
Builds on ApplicationQualityScorer for baseline metrics, adds LLM deep analysis.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class ResumeSection:
    name: str  # summary, experience, education, skills, projects, certifications
    content: str
    start_line: int = 0
    end_line: int = 0
    word_count: int = 0


@dataclass
class ATSScanResult:
    overall_score: int = 0  # 0-100
    sections_found: List[str] = field(default_factory=list)
    sections_missing: List[str] = field(default_factory=list)
    keyword_matches: int = 0
    matched_keywords: List[str] = field(default_factory=list)
    keyword_gaps: List[str] = field(default_factory=list)
    experience_years_detected: float = 0.0
    education_level: str = ""  # high_school, bachelors, masters, phd
    ats_compatibility: int = 0  # 0-100
    formatting_issues: List[str] = field(default_factory=list)
    content_issues: List[str] = field(default_factory=list)
    strengths: List[str] = field(default_factory=list)
    details: Dict[str, Any] = field(default_factory=dict)
    source: str = "fallback"

    def to_dict(self) -> dict:
        return {
            "overall_score": self.overall_score,
            "sections_found": self.sections_found,
            "sections_missing": self.sections_missing,
            "keyword_matches": self.keyword_matches,
            "matched_keywords": self.matched_keywords,
            "keyword_gaps": self.keyword_gaps,
            "experience_years_detected": self.experience_years_detected,
            "education_level": self.education_level,
            "ats_compatibility": self.ats_compatibility,
            "formatting_issues": self.formatting_issues,
            "content_issues": self.content_issues,
            "strengths": self.strengths,
            "details": self.details,
            "source": self.source,
        }


# ── Section detection patterns ──────────────────────────────────────────

_SECTION_PATTERNS = {
    "summary": [
        r"^(?:summary|profile|objective|about|overview)\s*$",
        r"^(?:professional\s+summary|career\s+summary|executive\s+summary)\s*$",
    ],
    "experience": [
        r"^(?:experience|work\s+experience|employment|work\s+history|professional\s+experience)\s*$",
        r"^(?:career\s+history|employment\s+history)\s*$",
    ],
    "education": [
        r"^(?:education|academic|degrees?|qualification)\s*$",
    ],
    "skills": [
        r"^(?:skills?|technologies|proficiencies|technical\s+skills?|core\s+competencies)\s*$",
    ],
    "projects": [
        r"^(?:projects?|portfolio|personal\s+projects?|key\s+projects?)\s*$",
    ],
    "certifications": [
        r"^(?:certifications?|licenses?|credentials?|certificates?)\s*$",
    ],
}

# ── Education detection ─────────────────────────────────────────────────

_EDUCATION_KEYWORDS = {
    "phd": ["ph.d", "phd", "doctorate", "doctoral"],
    "masters": ["master", "m.s.", "m.a.", "mba", "m.eng", "m.sc"],
    "bachelors": ["bachelor", "b.s.", "b.a.", "b.eng", "b.sc", "b.tech"],
    "high_school": ["high school", "diploma", "ged"],
}

# ── Experience year extraction ──────────────────────────────────────────

_EXP_PATTERNS = [
    r"(\d+)\+?\s*years?\s+(?:of\s+)?(?:experience|exp)",
    r"(\d+)\+?\s*yr",
    r"(\d{4})\s*[-–]\s*(?:present|current|\d{4})",
]


class ATSScanner:
    """Scan resumes mimicking real ATS parsing with optional LLM enhancement."""

    def __init__(self, llm_client=None):
        self._llm = llm_client

    def scan(
        self,
        resume_text: str,
        job_description: str = "",
        candidate_skills: Optional[List[str]] = None,
    ) -> ATSScanResult:
        """Scan a resume and return ATS compatibility analysis.

        Args:
            resume_text: Plain text content of the resume.
            job_description: Optional job description for keyword matching.
            candidate_skills: Optional list of candidate's actual skills.

        Returns:
            ATSScanResult with scores, issues, and recommendations.
        """
        if self._llm:
            try:
                return self._scan_llm(resume_text, job_description, candidate_skills)
            except Exception as e:
                logger.warning("LLM ATS scan failed, using fallback: %s", e)

        return self._scan_regex(resume_text, job_description, candidate_skills)

    def _scan_llm(
        self,
        resume_text: str,
        job_description: str,
        candidate_skills: Optional[List[str]],
    ) -> ATSScanResult:
        skills_text = ", ".join(candidate_skills or [])
        prompt = (
            "Analyze this resume for ATS (Applicant Tracking System) compatibility.\n\n"
            f"Resume:\n{resume_text[:4000]}\n\n"
            f"Job Description:\n{job_description[:2000] if job_description else 'N/A'}\n\n"
            f"Candidate Skills: {skills_text}\n\n"
            "Return JSON with:\n"
            "- overall_score: 0-100\n"
            "- sections_found: list of detected sections\n"
            "- sections_missing: list of missing important sections\n"
            "- keyword_matches: count of JD keywords found in resume\n"
            "- keyword_gaps: list of important keywords missing\n"
            "- experience_years_detected: estimated years of experience\n"
            "- education_level: high_school/bachelors/masters/phd\n"
            "- ats_compatibility: 0-100\n"
            "- formatting_issues: list of formatting problems\n"
            "- content_issues: list of content problems\n"
            "- strengths: list of resume strengths\n"
        )
        response = self._llm.generate(prompt, temperature=0.1, max_tokens=1500)
        import json

        data = json.loads(response)
        return ATSScanResult(
            overall_score=data.get("overall_score", 0),
            sections_found=data.get("sections_found", []),
            sections_missing=data.get("sections_missing", []),
            keyword_matches=data.get("keyword_matches", 0),
            keyword_gaps=data.get("keyword_gaps", []),
            experience_years_detected=data.get("experience_years_detected", 0),
            education_level=data.get("education_level", ""),
            ats_compatibility=data.get("ats_compatibility", 0),
            formatting_issues=data.get("formatting_issues", []),
            content_issues=data.get("content_issues", []),
            strengths=data.get("strengths", []),
            source="ai",
        )

    def _scan_regex(
        self,
        resume_text: str,
        job_description: str,
        candidate_skills: Optional[List[str]],
    ) -> ATSScanResult:
        result = ATSScanResult(source="fallback")

        if not resume_text:
            return result

        # 1. Section detection
        sections = self._detect_sections(resume_text)
        result.sections_found = [s.name for s in sections]
        all_section_names = set(_SECTION_PATTERNS.keys())
        result.sections_missing = sorted(all_section_names - set(result.sections_found))

        # 2. ATS compatibility (formatting)
        result.ats_compatibility = self._score_ats_compatibility(resume_text, result)

        # 3. Experience years detection
        result.experience_years_detected = self._extract_experience_years(resume_text)

        # 4. Education level
        result.education_level = self._detect_education_level(resume_text)

        # 5. Keyword matching against job description
        if job_description:
            kw_result = self._match_keywords(resume_text, job_description)
            result.keyword_matches = kw_result["matches"]
            result.matched_keywords = kw_result["matched"]
            result.keyword_gaps = kw_result["gaps"]

        # 6. Formatting issues
        result.formatting_issues = self._check_formatting(resume_text)

        # 7. Content issues
        result.content_issues = self._check_content(resume_text, sections)

        # 8. Strengths
        result.strengths = self._identify_strengths(result, resume_text)

        # 9. Overall score
        result.overall_score = self._compute_overall_score(result)

        return result

    def _detect_sections(self, text: str) -> List[ResumeSection]:
        lines = text.split("\n")
        sections = []

        for i, line in enumerate(lines):
            stripped = line.strip()
            header, separator, inline_content = stripped.partition(':')
            if not stripped or len(header) > 60:
                continue

            for section_name, patterns in _SECTION_PATTERNS.items():
                for pat in patterns:
                    if re.match(pat, header.strip(), re.I):
                        # Collect content until next section header
                        content_lines = [inline_content.strip()] if separator and inline_content.strip() else []
                        for j in range(i + 1, min(i + 50, len(lines))):
                            next_stripped = lines[j].strip()
                            if next_stripped and any(
                                re.match(p, next_stripped.partition(':')[0].strip(), re.I) for pats in _SECTION_PATTERNS.values() for p in pats
                            ):
                                break
                            if next_stripped:
                                content_lines.append(next_stripped)

                        content = "\n".join(content_lines)
                        sections.append(
                            ResumeSection(
                                name=section_name,
                                content=content,
                                start_line=i,
                                end_line=i + len(content_lines) + 1,
                                word_count=len(content.split()),
                            )
                        )
                        break

        return sections

    def _score_ats_compatibility(self, text: str, result: ATSScanResult) -> int:
        score = 70  # Base

        # Section presence
        essential = {"experience", "education", "skills"}
        found_essential = essential & set(result.sections_found)
        score += len(found_essential) * 8

        # Formatting checks
        if "\t" in text:
            score -= 5
        if text.count("  ") > 5:
            score -= 3
        if len(text) > 10000:
            score -= 5  # Too long

        # Has contact info
        if re.search(r"[\w.-]+@[\w.-]+\.\w+", text):
            score += 5
        if re.search(r"[\+]?[\d\-\(\)\s]{7,}", text):
            score += 3

        # Has bullet points (good for ATS)
        if re.search(r"^[\s]*[-•*]\s", text, re.M):
            score += 5

        return min(100, max(0, score))

    def _extract_experience_years(self, text: str) -> float:
        years = []
        for pat in _EXP_PATTERNS:
            matches = re.findall(pat, text, re.I)
            for m in matches:
                try:
                    val = float(m)
                    if 0 < val < 50:
                        years.append(val)
                except ValueError:
                    pass

        # Also try date ranges
        date_ranges = re.findall(r"(\d{4})\s*[-–]\s*(?:present|current|(\d{4}))", text, re.I)
        current_year = 2026
        for start_str, end_str in date_ranges:
            try:
                start = int(start_str)
                end = current_year if not end_str else int(end_str)
                if 1990 <= start <= current_year:
                    years.append(end - start)
            except ValueError:
                pass

        return max(years) if years else 0.0

    def _detect_education_level(self, text: str) -> str:
        text_lower = text.lower()
        for level, keywords in _EDUCATION_KEYWORDS.items():
            for kw in keywords:
                if kw in text_lower:
                    return level
        return ""

    def _match_keywords(self, resume_text: str, job_description: str) -> dict:
        resume_lower = resume_text.lower()

        # Extract meaningful words from JD
        jd_words = re.findall(r"\b[a-zA-Z]{3,}\b", job_description.lower())
        fillers = {
            "the",
            "and",
            "for",
            "with",
            "this",
            "that",
            "will",
            "are",
            "our",
            "your",
            "have",
            "been",
            "from",
            "they",
            "their",
            "would",
            "could",
            "should",
            "about",
            "into",
            "more",
            "also",
            "such",
            "each",
            "which",
            "these",
            "those",
            "than",
            "them",
            "some",
            "were",
            "what",
            "when",
            "where",
            "who",
            "how",
            "all",
            "any",
            "both",
            "few",
            "most",
            "other",
            "very",
            "just",
            "over",
        }
        jd_keywords = list(dict.fromkeys(w for w in jd_words if w not in fillers))

        matched = [kw for kw in jd_keywords[:30] if kw in resume_lower]
        gaps = [kw for kw in jd_keywords[:30] if kw not in resume_lower]

        return {"matches": len(matched), "matched": matched, "gaps": gaps[:10]}

    def _check_formatting(self, text: str) -> List[str]:
        issues = []
        if "\t" in text:
            issues.append("Contains tab characters — use spaces instead")
        if text.count("  ") > 10:
            issues.append("Excessive double spaces detected")
        if len(text) > 12000:
            issues.append("Resume is very long — consider trimming to 2 pages")
        if len(text) < 500:
            issues.append("Resume is very short — may lack sufficient detail")
        if re.search(r"[^\x00-\x7F]", text):
            issues.append("Contains non-ASCII characters — may cause ATS issues")
        return issues

    def _check_content(self, text: str, sections: List[ResumeSection]) -> List[str]:
        issues = []
        text_lower = text.lower()

        # No contact info
        if not re.search(r"[\w.-]+@[\w.-]+\.\w+", text):
            issues.append("No email address found")

        # No experience section
        if "experience" not in [s.name for s in sections]:
            issues.append("No experience/work history section detected")

        # No skills section
        if "skills" not in [s.name for s in sections]:
            issues.append("No skills section detected")

        # Passive voice indicators (too many)
        passive_count = len(re.findall(r"\b(?:was|were|been|being|is|are|am)\s+\w+ed\b", text_lower))
        if passive_count > 5:
            issues.append("Many passive voice constructions — prefer active voice")

        # Missing action verbs in experience
        action_verbs = [
            "built",
            "developed",
            "implemented",
            "designed",
            "led",
            "managed",
            "created",
            "improved",
            "increased",
            "reduced",
            "automated",
            "delivered",
            "launched",
            "optimized",
            "scaled",
            "architected",
        ]
        has_action_verbs = any(v in text_lower for v in action_verbs)
        if not has_action_verbs and "experience" in [s.name for s in sections]:
            issues.append("Experience section lacks strong action verbs")

        return issues

    def _identify_strengths(self, result: ATSScanResult, text: str) -> List[str]:
        strengths = []

        if len(result.sections_found) >= 4:
            strengths.append("Well-structured with clear section headers")

        if result.ats_compatibility >= 80:
            strengths.append("High ATS compatibility")

        if result.experience_years_detected >= 3:
            strengths.append(f"Detectable experience: {result.experience_years_detected:.0f}+ years")

        if result.education_level in ("bachelors", "masters", "phd"):
            strengths.append(f"Education level: {result.education_level}")

        if result.keyword_matches >= 10:
            strengths.append(f"Strong keyword matching ({result.keyword_matches} matches)")

        if re.search(r"\b\d+%?\b", text):
            strengths.append("Contains quantified achievements")

        return strengths

    def _compute_overall_score(self, result: ATSScanResult) -> int:
        weights = {
            "ats_compat": 0.25,
            "sections": 0.20,
            "keywords": 0.25,
            "content": 0.15,
            "experience": 0.15,
        }

        # ATS compatibility
        ats = result.ats_compatibility

        # Section completeness (6 essential sections)
        section_score = min(100, (len(result.sections_found) / 5) * 100)

        # Keyword matching
        if result.keyword_matches + len(result.keyword_gaps) > 0:
            total_kw = result.keyword_matches + len(result.keyword_gaps)
            keyword_score = (result.keyword_matches / total_kw) * 100
        else:
            keyword_score = 60  # No JD provided

        # Content quality (inverse of issues)
        total_issues = len(result.formatting_issues) + len(result.content_issues)
        content_score = max(0, 100 - (total_issues * 12))

        # Experience
        exp_score = min(100, 40 + result.experience_years_detected * 10)

        overall = int(
            ats * weights["ats_compat"]
            + section_score * weights["sections"]
            + keyword_score * weights["keywords"]
            + content_score * weights["content"]
            + exp_score * weights["experience"]
        )

        return min(100, max(0, overall))
