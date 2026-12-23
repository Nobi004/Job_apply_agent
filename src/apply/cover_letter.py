from pathlib import Path
from typing import Dict, Optional


def _load_profile(user_id: int):
    """Return the requesting user's CandidateProfile, or None."""
    from src.db import create_session
    from src.models.candidate import CandidateProfile

    session = create_session()
    try:
        return session.query(CandidateProfile).filter_by(user_id=user_id).first()
    except Exception:
        return None
    finally:
        session.close()


def _candidate_signature(user_id: int, candidate_profile=None):
    """Resolve candidate contact header/footer from CandidateProfile.

    Falls back to template placeholders without hardcoded PII.
    """
    if candidate_profile is None:
        return "{{name}}", "{{location}}  |  {{phone}}  |  {{email}}", "{{email}}  |  {{phone}}"
    name = getattr(candidate_profile, "name", None) or "{{name}}"
    email = getattr(candidate_profile, "email", None) or "{{email}}"
    phone = getattr(candidate_profile, "phone", None) or ""
    location = getattr(candidate_profile, "location", None) or ""
    header = "  |  ".join(p for p in [location, phone, email] if p)
    footer = "  |  ".join(p for p in [email, phone] if p)
    return name, header, footer


class CoverLetterGenerator:
    BASE_DIR = Path(__file__).parent.parent.parent
    OUTPUT_DIR = BASE_DIR / "data" / "cover_letters"

    TEMPLATE = """{name}
{contact_header}

{position}
{company}
{location}

Hi,

{body}

Thanks for reading.

{name}
{contact_footer}"""

    def generate(
        self,
        job: Dict,
        user_id: int,
        application_id: Optional[int] = None,
        candidate_profile: Optional[object] = None,
    ) -> str:
        company = job.get("company", "Your Company")
        position = job.get("title", "AI Engineer")
        location = job.get("location", "Remote")

        if candidate_profile is None:
            candidate_profile = _load_profile(user_id)

        name, contact_header, contact_footer = _candidate_signature(user_id, candidate_profile=candidate_profile)

        cover_letter = self.TEMPLATE.format(
            name=name,
            contact_header=contact_header,
            contact_footer=contact_footer,
            position=position,
            company=company,
            location=location,
            body=self._get_body(position, company, candidate_profile),
        )

        output_dir = self.OUTPUT_DIR / str(user_id)
        output_dir.mkdir(parents=True, exist_ok=True)
        filename = application_id if application_id is not None else f"job-{int(job.get('id') or 0)}"
        filepath = output_dir / f"{filename}.txt"
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(cover_letter)

        return str(filepath)

    def _get_body(self, position: str, company: str, profile: Optional[object]) -> str:
        """Body built only from the job and this user's own profile; missing fields are omitted."""
        paragraphs = [f"I'm applying for the {position} role at {company}."]

        title = (getattr(profile, "title", None) or "").strip()
        if title:
            paragraphs.append(f"My professional title: {title}.")

        summary = (getattr(profile, "summary", None) or "").strip()
        if summary:
            paragraphs.append(summary)

        paragraphs.append("I'd be happy to jump on a short call if useful.")
        return "\n\n".join(paragraphs)
