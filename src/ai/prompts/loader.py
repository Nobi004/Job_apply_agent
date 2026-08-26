"""Prompt template loader."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, Optional

import yaml

logger = logging.getLogger(__name__)

PROMPTS_DIR = Path(__file__).parent
TEMPLATES_FILE = PROMPTS_DIR / "templates.yaml"


class PromptTemplate:
    """A prompt template with system and user parts."""

    def __init__(self, system: str = "", user: str = ""):
        self.system = system.strip()
        self.user = user.strip()

    def format(self, **kwargs: Any) -> Dict[str, str]:
        """Render the template with variables.

        Returns:
            {"system": rendered_system, "user": rendered_user}
        """
        return {
            "system": self.system.format(**kwargs) if self.system else "",
            "user": self.user.format(**kwargs),
        }

    def render_user(self, **kwargs: Any) -> str:
        """Render just the user part."""
        return self.user.format(**kwargs)

    def render_system(self, **kwargs: Any) -> str:
        """Render just the system part."""
        return self.system.format(**kwargs) if self.system else ""


class PromptLibrary:
    """Load and manage prompt templates."""

    def __init__(self, templates_path: Optional[str] = None):
        self.path = Path(templates_path) if templates_path else TEMPLATES_FILE
        self._templates: Dict[str, PromptTemplate] = {}
        self._load()

    def _load(self):
        if not self.path.exists():
            logger.warning("Templates file not found: %s", self.path)
            return

        with open(self.path, "r") as f:
            data = yaml.safe_load(f)

        if not data:
            return

        for name, template_data in data.items():
            self._templates[name] = PromptTemplate(
                system=template_data.get("system", ""),
                user=template_data.get("user", ""),
            )

        logger.info("Loaded %d prompt templates", len(self._templates))

    def get(self, name: str) -> Optional[PromptTemplate]:
        """Get a template by name."""
        return self._templates.get(name)

    def list_templates(self) -> list:
        """List all available template names."""
        return list(self._templates.keys())

    def add_template(self, name: str, system: str = "", user: str = ""):
        """Add or update a template at runtime."""
        self._templates[name] = PromptTemplate(system=system, user=user)

    def render(self, name: str, **kwargs: Any) -> Dict[str, str]:
        """Render a template by name."""
        template = self.get(name)
        if template is None:
            raise KeyError(f"Template '{name}' not found. Available: {self.list_templates()}")
        return template.format(**kwargs)


# Global library instance
_library: Optional[PromptLibrary] = None


def get_library() -> PromptLibrary:
    global _library
    if _library is None:
        _library = PromptLibrary()
    return _library


def render_prompt(name: str, **kwargs: Any) -> Dict[str, str]:
    """Convenience function to render a named template."""
    return get_library().render(name, **kwargs)
