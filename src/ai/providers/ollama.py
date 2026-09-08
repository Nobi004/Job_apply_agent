"""Ollama self-hosted LLM provider."""

from __future__ import annotations

import logging
import time
from typing import Dict, List, Optional

import requests

from ..client import BaseLLMClient, LLMResponse

logger = logging.getLogger(__name__)

# Pricing is free for local models
MODEL_PRICING = {"input": 0.0, "output": 0.0}


class OllamaClient(BaseLLMClient):
    """Ollama local model client via REST API."""

    def __init__(
        self,
        model: str = "llama3.1",
        base_url: str = "http://localhost:11434",
        **kwargs,
    ):
        self.model = model or "llama3.1"
        self.base_url = base_url.rstrip("/")

    def _generate_impl(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> LLMResponse:
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }

        start = time.monotonic()
        try:
            resp = requests.post(
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=120,
            )
            resp.raise_for_status()
        except requests.ConnectionError:
            raise ConnectionError(f"Cannot connect to Ollama at {self.base_url}. Is it running?")
        except requests.Timeout:
            raise TimeoutError(f"Ollama request timed out (120s). Model: {self.model}")
        latency_ms = (time.monotonic() - start) * 1000

        data = resp.json()
        content = data.get("message", {}).get("content", "")
        prompt_tokens = data.get("prompt_eval_count", 0)
        completion_tokens = data.get("eval_count", 0)

        return LLMResponse(
            content=content,
            model=self.model,
            provider="ollama",
            tokens_used=prompt_tokens + completion_tokens,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=0.0,
            latency_ms=latency_ms,
            metadata={"total_duration_ns": data.get("total_duration", 0)},
        )

    def generate(
        self,
        prompt: str,
        system: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        stop: Optional[List[str]] = None,
    ) -> LLMResponse:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        return self._generate_impl(messages, temperature, max_tokens)

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> LLMResponse:
        return self._generate_impl(messages, temperature, max_tokens)

    def list_models(self) -> List[str]:
        """List available models on the Ollama server."""
        try:
            resp = requests.get(f"{self.base_url}/api/tags", timeout=10)
            resp.raise_for_status()
            data = resp.json()
            return [m["name"] for m in data.get("models", [])]
        except Exception:
            return []

    def pull_model(self, model_name: Optional[str] = None) -> bool:
        """Pull/download a model from Ollama registry."""
        model = model_name or self.model
        try:
            resp = requests.post(
                f"{self.base_url}/api/pull",
                json={"name": model},
                timeout=600,
            )
            resp.raise_for_status()
            return True
        except Exception as e:
            logger.error("Failed to pull model %s: %s", model, e)
            return False

    def is_available(self) -> bool:
        try:
            resp = requests.get(f"{self.base_url}/api/tags", timeout=5)
            return resp.status_code == 200  # type: ignore[no-any-return]
        except Exception:
            return False
