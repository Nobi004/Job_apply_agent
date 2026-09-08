"""AI Feature Orchestrator.

Routes AI feature requests to the appropriate handler.
Provides graceful fallback when LLM is unavailable.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from .client import LLMClient
from .providers import create_client

logger = logging.getLogger(__name__)


class AIOrchestrator:
    """Central coordinator for all AI features."""

    def __init__(self, llm_client: Optional[LLMClient] = None):
        if llm_client:
            self.llm: Optional[LLMClient] = llm_client
        else:
            self.llm = self._create_default_client()
        self._features: dict[str, Any] = {}

    @classmethod
    def _create_default_client(cls) -> Optional[LLMClient]:
        try:
            provider = create_client()
            return LLMClient(provider=provider)
        except Exception as e:
            logger.warning("Failed to create LLM client: %s", e)
            return None

    def _get_feature(self, name: str):
        if name not in self._features:
            if self.llm is None:
                return None
            self._features[name] = self._create_feature(name)
        return self._features[name]

    def _create_feature(self, name: str):
        assert self.llm is not None
        llm = self.llm
        from .features.cover_letter import AICoverLetterGenerator
        from .features.explainer import AIJobExplainer
        from .features.interview import AIInterviewPrep
        from .features.job_parser import AIJobParser
        from .features.outreach import AIOutreachGenerator
        from .features.qa import AIQuestionAnswerer
        from .features.resume import AIResumeBullets

        features = {
            "cover_letter": lambda: AICoverLetterGenerator(llm),
            "resume": lambda: AIResumeBullets(llm),
            "qa": lambda: AIQuestionAnswerer(llm),
            "outreach": lambda: AIOutreachGenerator(llm),
            "interview": lambda: AIInterviewPrep(llm),
            "job_parser": lambda: AIJobParser(llm),
            "explainer": lambda: AIJobExplainer(llm),
        }

        factory = features.get(name)
        if factory:
            return factory()
        raise ValueError(f"Unknown AI feature: {name}")

    @property
    def cover_letter(self):
        return self._get_feature("cover_letter")

    @property
    def resume(self):
        return self._get_feature("resume")

    @property
    def qa(self):
        return self._get_feature("qa")

    @property
    def outreach(self):
        return self._get_feature("outreach")

    @property
    def interview(self):
        return self._get_feature("interview")

    @property
    def job_parser(self):
        return self._get_feature("job_parser")

    @property
    def explainer(self):
        return self._get_feature("explainer")

    def is_available(self) -> bool:
        return self.llm is not None and self.llm.is_available()

    def health_check(self) -> Dict[str, Any]:
        provider_name = None
        if self.llm and hasattr(self.llm, "provider"):
            provider_name = self.llm.provider.__class__.__name__
        elif self.llm:
            provider_name = self.llm.__class__.__name__
        return {
            "llm_available": self.is_available(),
            "provider": provider_name,
        }
