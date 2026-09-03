"""Tests for Phase 6.4 — JS Renderer Abstraction."""
import os
os.environ["TESTING"] = "1"

from unittest.mock import patch, MagicMock
from pathlib import Path

from src.apply.renderer import ResumeRenderer, RenderResult


class TestRenderResult:
    def test_default_values(self):
        r = RenderResult()
        assert r.success is False
        assert r.errors == []

    def test_to_dict(self):
        r = RenderResult(success=True, docx_path="/tmp/test.docx", warnings=["PDF skipped"])
        d = r.to_dict()
        assert d["success"] is True
        assert d["docx_path"] == "/tmp/test.docx"
        assert "PDF skipped" in d["warnings"]


class TestResumeRenderer:
    def test_is_available_false_when_no_node(self):
        renderer = ResumeRenderer()
        with patch("subprocess.run", side_effect=FileNotFoundError):
            assert renderer.is_available() is False

    def test_is_available_false_when_no_generator(self):
        renderer = ResumeRenderer(base_dir=Path("/nonexistent"))
        assert renderer.is_available() is False

    def test_is_available_true_when_node_and_script_exist(self):
        renderer = ResumeRenderer()
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0, stdout="v18.0.0")
            with patch.object(Path, "exists", return_value=True):
                assert renderer.is_available() is True

    def test_render_fails_when_not_available(self):
        renderer = ResumeRenderer()
        with patch.object(renderer, "is_available", return_value=False):
            result = renderer.render({"personal": {"name": "Test"}})
            assert result.success is False
            assert "not available" in result.errors[0].lower()

    def test_render_success(self):
        renderer = ResumeRenderer()
        with patch.object(renderer, "is_available", return_value=True), \
             patch("subprocess.run") as mock_run, \
             patch.object(Path, "exists", return_value=True), \
             patch.object(Path, "mkdir"), \
             patch.object(Path, "unlink"), \
             patch.object(Path, "rename"):
            mock_run.return_value = MagicMock(returncode=0)
            result = renderer.render(
                {"personal": {"name": "Test"}, "skills": []},
                filename_prefix="test",
                convert_pdf=False,
            )
            assert result.success is True

    def test_render_timeout(self):
        import subprocess as sp
        renderer = ResumeRenderer()
        with patch.object(renderer, "is_available", return_value=True), \
             patch("subprocess.run", side_effect=sp.TimeoutExpired("node", 30)), \
             patch.object(Path, "exists", return_value=True), \
             patch.object(Path, "mkdir"):
            result = renderer.render({"personal": {"name": "Test"}})
            assert result.success is False
            assert "timed out" in result.errors[0].lower()

    def test_render_generator_failure(self):
        import subprocess as sp
        renderer = ResumeRenderer()
        with patch.object(renderer, "is_available", return_value=True), \
             patch("subprocess.run", side_effect=sp.CalledProcessError(1, "node")), \
             patch.object(Path, "exists", return_value=True), \
             patch.object(Path, "mkdir"):
            result = renderer.render({"personal": {"name": "Test"}})
            assert result.success is False
            assert "failed" in result.errors[0].lower()

    def test_convert_to_pdf_skips_when_libreoffice_unavailable(self):
        import subprocess as sp
        renderer = ResumeRenderer()
        docx_path = Path("/tmp/test.docx")
        pdf_path = Path("/tmp/test.pdf")
        with patch("subprocess.run", side_effect=FileNotFoundError):
            result = renderer._convert_to_pdf(docx_path, pdf_path)
            assert result is False

    def test_convert_to_pdf_success_libreoffice(self):
        renderer = ResumeRenderer()
        docx_path = Path("/tmp/test.docx")
        pdf_path = Path("/tmp/test.pdf")
        with patch("subprocess.run") as mock_run, \
             patch.object(Path, "exists", return_value=True):
            mock_run.return_value = MagicMock(returncode=0)
            result = renderer._convert_to_pdf(docx_path, pdf_path)
            assert result is True

    def test_load_base_config_returns_dict(self):
        renderer = ResumeRenderer()
        with patch.object(Path, "exists", return_value=False):
            config = renderer.load_base_config()
            assert isinstance(config, dict)
