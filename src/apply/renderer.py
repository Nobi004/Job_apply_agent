"""Resume Renderer — proper abstraction over resume.generator.js.

Wraps the Node.js subprocess call with error handling, availability
checking, and a clean API for rendering resumes to DOCX/PDF.
"""

import json
import logging
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).parent.parent.parent
JS_GENERATOR = BASE_DIR / "resume.generator.js"
BASE_CONFIG = BASE_DIR / "resume.config.infosys.js"
OUTPUT_DIR = BASE_DIR / "data" / "resumes"


@dataclass
class RenderResult:
    """Result of a resume render operation."""

    success: bool = False
    docx_path: Optional[str] = None
    pdf_path: Optional[str] = None
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "docx_path": self.docx_path,
            "pdf_path": self.pdf_path,
            "errors": self.errors,
            "warnings": self.warnings,
        }


class ResumeRenderer:
    """Renders resumes to DOCX/PDF via resume.generator.js."""

    def __init__(self, base_dir: Optional[Path] = None, output_dir: Optional[Path] = None):
        self._base_dir = base_dir or BASE_DIR
        self._js_generator = self._base_dir / "resume.generator.js"
        self._base_config = self._base_dir / "resume.config.infosys.js"
        self._output_dir = output_dir or OUTPUT_DIR

    def is_available(self) -> bool:
        """Check if Node.js and the generator script are available."""
        if not self._js_generator.exists():
            return False
        try:
            result = subprocess.run(
                ["node", "--version"],
                capture_output=True,
                timeout=5,
            )
            return result.returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False

    def render(
        self,
        config: Dict[str, Any],
        filename_prefix: str = "resume",
        convert_pdf: bool = True,
    ) -> RenderResult:
        """Render resume to DOCX (and optionally PDF).

        Args:
            config: Resume config dict matching resume.generator.js format.
            filename_prefix: Prefix for output filename.
            convert_pdf: Whether to attempt PDF conversion.

        Returns:
            RenderResult with paths and status.
        """
        self._output_dir.mkdir(parents=True, exist_ok=True)

        if not self.is_available():
            return RenderResult(
                success=False,
                errors=["Node.js or resume.generator.js not available"],
            )

        temp_config = self._write_temp_config(config)
        try:
            return self._run_generator(temp_config, filename_prefix, convert_pdf)
        finally:
            if temp_config.exists():
                temp_config.unlink(missing_ok=True)

    def _run_generator(
        self,
        temp_config: Path,
        filename_prefix: str,
        convert_pdf: bool,
    ) -> RenderResult:
        """Run the Node.js generator and collect output."""
        _errors: list[str] = []
        warnings = []

        try:
            subprocess.run(
                ["node", str(self._js_generator), str(temp_config)],
                cwd=str(self._base_dir),
                check=True,
                timeout=30,
            )
        except subprocess.TimeoutExpired:
            return RenderResult(success=False, errors=["Generator timed out (30s)"])
        except subprocess.CalledProcessError as e:
            return RenderResult(success=False, errors=[f"Generator failed: {e}"])
        except FileNotFoundError:
            return RenderResult(success=False, errors=["Node.js not found"])

        # Find the generated file
        docx_path = self._output_dir / f"{filename_prefix}_resume.docx"
        generated = self._find_generated_docx()

        if generated and generated.exists():
            if docx_path.exists():
                docx_path.unlink()
            generated.rename(docx_path)
        elif not docx_path.exists():
            return RenderResult(success=False, errors=["Generated DOCX not found"])

        pdf_path: Optional[Path] = self._output_dir / f"{filename_prefix}_resume.pdf"
        if convert_pdf:
            pdf_ok = self._convert_to_pdf(docx_path, pdf_path)  # type: ignore[arg-type]
            if not pdf_ok:
                warnings.append("PDF conversion skipped (LibreOffice/docx2pdf not available)")
                pdf_path = None
        else:
            pdf_path = None

        return RenderResult(
            success=True,
            docx_path=str(docx_path),
            pdf_path=str(pdf_path) if pdf_path and pdf_path.exists() else None,
            warnings=warnings,
        )

    def _find_generated_docx(self) -> Optional[Path]:
        """Find the DOCX file generated by the script."""
        for f in self._base_dir.glob("*.docx"):
            if f.name.startswith("MD_") or f.name.startswith("resume"):
                return f
        return None

    def _write_temp_config(self, config: Dict[str, Any]) -> Path:
        """Write config to a temp file for the JS generator."""
        temp_path = self._base_dir / "resume.config.temp.js"
        with open(temp_path, "w", encoding="utf-8") as f:
            f.write(f"module.exports = {json.dumps(config, indent=2, ensure_ascii=False)};\n")
        return temp_path

    def _convert_to_pdf(self, docx_path: Path, pdf_path: Path) -> bool:
        """Attempt PDF conversion via LibreOffice or docx2pdf."""
        if not docx_path.exists():
            return False

        # Try LibreOffice
        try:
            subprocess.run(
                ["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(pdf_path.parent), str(docx_path)],
                check=True,
                timeout=30,
            )
            return pdf_path.exists()
        except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
            pass

        # Try docx2pdf
        try:
            from docx2pdf import convert

            convert(str(docx_path), str(pdf_path))
            return pdf_path.exists()
        except (ImportError, Exception):
            pass

        return False

    def load_base_config(self) -> Dict[str, Any]:
        """Load the base resume config from resume.config.infosys.js."""
        if not self._base_config.exists():
            return {}
        try:
            result = subprocess.run(
                ["node", "-e", f"console.log(JSON.stringify(require('./{self._base_config.name}')))"],
                capture_output=True,
                text=True,
                cwd=str(self._base_dir),
                timeout=10,
            )
            return json.loads(result.stdout)  # type: ignore[no-any-return]
        except (subprocess.TimeoutExpired, json.JSONDecodeError, FileNotFoundError):
            return {}
