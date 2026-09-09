from pathlib import Path
from typing import Dict, Optional


def _candidate_signature(session=None, candidate_profile=None):
    """Resolve candidate contact header/footer from CandidateProfile.

    Prefers explicit candidate_profile, then DB lookup via EvidenceStore,
    falls back to template placeholders without hardcoded PII.
    """
    try:
        if candidate_profile is not None:
            name = getattr(candidate_profile, "name", None) or "{{name}}"
            email = getattr(candidate_profile, "email", None) or "{{email}}"
            phone = getattr(candidate_profile, "phone", None) or "{{phone}}"
            location = getattr(candidate_profile, "location", None) or ""
            header = "  |  ".join(p for p in [location, phone, email] if p)
            footer = "  |  ".join(p for p in [email, phone] if p)
            return name, header or "{{location}}  |  {{phone}}  |  {{email}}", footer or "{{email}}  |  {{phone}}"
        # DB-backed lookup via EvidenceStore
        from src.candidate.evidence_store import EvidenceStore
        from src.db import create_session as _create_session
        from src.models.candidate import CandidateProfile

        close_after = False
        if session is None:
            session = _create_session()
            close_after = True
        try:
            prof = session.query(CandidateProfile).first()
            if prof and getattr(prof, "email", None):
                location = prof.location or ""
                phone = prof.phone or ""
                email = prof.email or ""
                name = prof.name or "{{name}}"
                header = "  |  ".join(p for p in [location, phone, email] if p)
                footer = "  |  ".join(p for p in [email, phone] if p)
                return name, header or "{{location}}  |  {{phone}}  |  {{email}}", footer or "{{email}}  |  {{phone}}"
        finally:
            if close_after:
                session.close()
    except Exception:
        pass
    return "{{name}}", "{{location}}  |  {{phone}}  |  {{email}}", "{{email}}  |  {{phone}}"


class CoverLetterGenerator:
    BASE_DIR = Path(__file__).parent.parent.parent
    OUTPUT_DIR = BASE_DIR / "data" / "cover_letters"

    TEMPLATE = """{name}
{contact_header}
github.com/Nobi004  |  linkedin.com/in/nobi004

{position}
{company}
{location}

Hi,

{hook}

{body}

I'm based in Bangladesh and fully available for remote work across time zones. Happy to walk through any of the systems I've built or jump on a short call if useful.

Thanks for reading.

{name}
{contact_footer}"""

    def generate(self, job: Dict, candidate_profile: Optional[object] = None) -> str:
        self.OUTPUT_DIR.mkdir(exist_ok=True)

        company = job.get("company", "Your Company")
        position = job.get("title", "AI Engineer")
        location = job.get("location", "Remote")

        hook = self._get_hook(job, position, company)
        body = self._get_body(job)

        name, contact_header, contact_footer = _candidate_signature(candidate_profile=candidate_profile)

        cover_letter = self.TEMPLATE.format(
            name=name,
            contact_header=contact_header,
            contact_footer=contact_footer,
            position=position,
            company=company,
            location=location,
            hook=hook,
            body=body,
        )

        company_slug = company.replace(" ", "_").replace("/", "_")
        filepath = self.OUTPUT_DIR / f"cover_letter_{company_slug}.txt"
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(cover_letter)

        return str(filepath)

    def _get_hook(self, job: Dict, position: str, company: str) -> str:
        description = job.get("description", "").lower()

        if "agentic" in description or "agent" in description:
            return (
                f"I've been building production agentic systems for the past year, "
                f"and the {position} role at {company} looks like the exact problem "
                f"space I want to go deeper on."
            )
        elif "rag" in description or "retrieval" in description:
            return (
                f"My recent work has been heavily focused on RAG pipelines and "
                f"vector retrieval systems. The {position} role at {company} "
                f"aligns well with what I've been building in production."
            )
        elif "llm" in description or "language model" in description:
            return (
                f"I've spent the past year shipping production LLM applications "
                f"- from multi-agent orchestration to evaluation tooling. The "
                f"{position} role at {company} is exactly the kind of work I want "
                f"to do more of."
            )
        else:
            return (
                f"I'm applying for the {position} role at {company} because I've "
                f"spent the past year building production AI systems, and this "
                f"feels like the exact problem space I want to go deeper on."
            )

    def _get_body(self, job: Dict) -> str:
        description = job.get("description", "").lower()

        highlights = [
            "I designed and shipped a LangGraph multi-agent system that turns "
            "natural language into validated SQL, with tool use and multi-step reasoning.",
            "I built Driftgate, a lightweight Go CLI for LLM regression testing, "
            "because I got tired of agents quietly breaking after prompt or model changes.",
            "On the product side, I launched Voice Mind, a RAG voice assistant that "
            "hit 1,000+ installs in its first week, and an open-source event-driven "
            "agent runtime (AURA) with proper governance and capability controls.",
        ]

        if "typescript" in description or "ts" in description:
            highlights.append(
                "I know the role leans on TypeScript and coding agents; my strongest "
                "production work so far is in Python, but I'm a fast learner and "
                "already spend a lot of time reading agent research and iterating on "
                "orchestration patterns."
            )

        if "evaluation" in description or "eval" in description:
            highlights.append(
                "The evaluation and reliability side of the job is something I care "
                "about deeply - I've built tooling specifically for this."
            )

        body = "Most of my recent work has been around making AI systems actually reliable. "
        body += " ".join(highlights[:3])

        if len(highlights) > 3:
            body += " " + " ".join(highlights[3:])

        return body
