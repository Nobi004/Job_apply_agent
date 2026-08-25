import subprocess
import json
from pathlib import Path
from typing import Dict

from ..config import load_config


class ResumeGenerator:
    BASE_DIR = Path(__file__).parent.parent.parent
    JS_GENERATOR = BASE_DIR / "resume.generator.js"
    BASE_CONFIG = BASE_DIR / "resume.config.infosys.js"
    OUTPUT_DIR = BASE_DIR / "data" / "resumes"

    def generate(self, job: Dict) -> Dict[str, str]:
        self.OUTPUT_DIR.mkdir(exist_ok=True)

        config = self._load_base_config()
        tailored = self._tailor_config(config, job)
        temp_config = self._write_temp_config(tailored)

        try:
            subprocess.run(
                ["node", str(self.JS_GENERATOR), str(temp_config)],
                cwd=str(self.BASE_DIR),
                check=True,
                timeout=30,
            )

            company_slug = job.get("company", "unknown").replace(" ", "_").replace("/", "_")
            docx_path = self.OUTPUT_DIR / f"{company_slug}_resume.docx"
            pdf_path = self.OUTPUT_DIR / f"{company_slug}_resume.pdf"

            generated = self.BASE_DIR / "MD_MAHMUDUN_NOBI_Infosys_GenAI_Engineer_Resume.docx"
            if generated.exists():
                if docx_path.exists():
                    docx_path.unlink()
                generated.rename(docx_path)

            self._convert_to_pdf(docx_path, pdf_path)

            return {"docx": str(docx_path), "pdf": str(pdf_path)}
        finally:
            if temp_config.exists():
                temp_config.unlink()

    def _tailor_config(self, config: dict, job: Dict) -> dict:
        config = config.copy()
        config["header"] = config["header"].copy()
        config["header"]["title"] = self._get_title(job)
        config["summary"] = self._get_summary(job)
        config["skills"] = self._reorder_skills(job, config.get("skills", []))
        return config

    def _get_title(self, job: Dict) -> str:
        title = job.get("title", "").lower()
        description = job.get("description", "").lower()
        combined = f"{title} {description}"

        if any(w in title for w in ["senior", "sr.", "lead"]):
            prefix = "Senior "
        elif any(w in title for w in ["staff", "principal"]):
            prefix = "Staff "
        else:
            prefix = ""

        if any(w in combined for w in ["gen ai", "generative ai", "llm"]):
            role = "Gen AI Engineer"
        elif any(w in combined for w in ["agentic", "agent"]):
            role = "Agentic AI Engineer"
        elif any(w in combined for w in ["ml", "machine learning"]):
            role = "ML Engineer"
        elif any(w in combined for w in ["cv", "computer vision"]):
            role = "Computer Vision Engineer"
        elif any(w in combined for w in ["nlp", "natural language"]):
            role = "NLP Engineer"
        elif any(w in combined for w in ["data scientist"]):
            role = "Data Scientist"
        else:
            role = "AI Engineer"

        return f"{prefix}{role}  |  Agentic AI Systems & Automation"

    def _get_summary(self, job: Dict) -> str:
        description = job.get("description", "").lower()

        base = (
            "AI Engineer with hands-on production experience building agentic "
            "AI systems, LLM applications, automation workflows, document-intelligence "
            "pipelines, and AI runtimes. Experienced in multi-agent LLM orchestration "
            "with LangGraph/LangChain, tool use and function calling, OpenAI and Gemini "
            "API integration, RAG and FAISS vector retrieval, and event-driven agentic "
            "architecture. Built and shipped Driftgate, a zero-dependency LLM "
            "regression-testing CLI, and AURA, an open-source event-driven agentic "
            "runtime with governance-gated capability execution. Production systems "
            "are attributed with $250K+ in revenue impact, including Voice Mind, which "
            "reached 1,000+ installs within 7 days. Published IEEE researcher with "
            "applied deep-learning experience in computer vision and interpretable AI."
        )

        additions = []
        if "fine-tun" in description or "training" in description:
            additions.append("Proven expertise in model fine-tuning with LoRA, PEFT, and PyTorch.")
        if "evaluation" in description or "eval" in description:
            additions.append("Deep experience building LLM evaluation harnesses and regression-testing tools.")
        if "production" in description or "deploy" in description:
            additions.append("Strong track record shipping production AI systems that reach real users.")
        if "team lead" in description or "leadership" in description:
            additions.append("Proven technical leadership setting direction and mentoring engineering teams.")

        if additions:
            return base + " " + " ".join(additions)
        return base

    def _reorder_skills(self, job: Dict, skills: list) -> list:
        description = job.get("description", "").lower()
        for skill_group in skills:
            items_lower = skill_group.get("items", "").lower()
            score = sum(1 for w in description.split() if len(w) > 3 and w in items_lower)
            skill_group["_priority"] = score
        skills.sort(key=lambda x: x.get("_priority", 0), reverse=True)
        for s in skills:
            s.pop("_priority", None)
        return skills

    def _load_base_config(self) -> dict:
        result = subprocess.run(
            ["node", "-e", "console.log(JSON.stringify(require('./resume.config.infosys.js')))"],
            capture_output=True,
            text=True,
            cwd=str(self.BASE_DIR),
        )
        return json.loads(result.stdout)

    def _write_temp_config(self, config: dict) -> Path:
        temp_path = self.BASE_DIR / "resume.config.temp.js"
        with open(temp_path, "w", encoding="utf-8") as f:
            f.write(f"module.exports = {json.dumps(config, indent=2, ensure_ascii=False)};\n")
        return temp_path

    def _convert_to_pdf(self, docx_path: Path, pdf_path: Path):
        import time
        if not docx_path.exists():
            return
        try:
            subprocess.run(
                ["soffice", "--headless", "--convert-to", "pdf",
                 "--outdir", str(pdf_path.parent), str(docx_path)],
                check=True,
                timeout=30,
            )
            return
        except (subprocess.CalledProcessError, FileNotFoundError):
            pass
        time.sleep(1)
        try:
            from docx2pdf import convert
            convert(str(docx_path), str(pdf_path))
        except Exception as e:
            print(f"  [Resume] PDF conversion failed: {e}")
