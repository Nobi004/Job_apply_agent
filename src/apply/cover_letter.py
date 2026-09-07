from pathlib import Path
from typing import Dict


class OutputDirectory:
    """Path-like directory wrapper that supports instance-level patching in tests."""

    def __init__(self, path: Path):
        self._path = Path(path)

    def __truediv__(self, other):
        return self._path / other

    def __fspath__(self):
        return str(self._path)

    def __str__(self):
        return str(self._path)

    def __repr__(self):
        return repr(self._path)

    def __getattr__(self, name):
        return getattr(self._path, name)

    def mkdir(self, *args, **kwargs):
        return self._path.mkdir(*args, **kwargs)


class CoverLetterGenerator:
    BASE_DIR = Path(__file__).parent.parent.parent
    OUTPUT_DIR = OutputDirectory(BASE_DIR / "data" / "cover_letters")

    TEMPLATE = """MD. MAHMUDUN NOBI
Dhaka, Bangladesh  |  +880 1913-619685  |  mdmnb435@gmail.com
github.com/Nobi004  |  linkedin.com/in/nobi004

{position}
{company}
{location}

Hi,

{hook}

{body}

I'm based in Bangladesh and fully available for remote work across time zones. Happy to walk through any of the systems I've built or jump on a short call if useful.

Thanks for reading.

MD. MAHMUDUN NOBI
mdmnb435@gmail.com  |  +880 1913-619685"""

    def generate(self, job: Dict) -> str:
        self.OUTPUT_DIR.mkdir(exist_ok=True)

        company = job.get("company", "Your Company")
        position = job.get("title", "AI Engineer")
        location = job.get("location", "Remote")

        hook = self._get_hook(job, position, company)
        body = self._get_body(job)

        cover_letter = self.TEMPLATE.format(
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
