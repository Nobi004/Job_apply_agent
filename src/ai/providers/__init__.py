"""LLM provider factory."""

from __future__ import annotations

import logging
import os
from typing import Optional

from ..client import BaseLLMClient

logger = logging.getLogger(__name__)

PROVIDERS = {
    "openai": "src.ai.providers.openai.OpenAIClient",
    "anthropic": "src.ai.providers.anthropic.AnthropicClient",
    "ollama": "src.ai.providers.ollama.OllamaClient",
    "litellm": "src.ai.providers.litellm.LiteLLMClient",
    "openrouter": "src.ai.providers.openrouter.OpenRouterClient",
}


def create_client(
    provider: Optional[str] = None,
    model: Optional[str] = None,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    **kwargs,
) -> BaseLLMClient:
    """Create an LLM client from provider name.

    Reads from environment if not specified:
        LLM_PROVIDER, LLM_MODEL, LLM_API_KEY, OLLAMA_BASE_URL
    """
    provider = provider or os.getenv("LLM_PROVIDER", "ollama")
    model = model or os.getenv("LLM_MODEL", "")
    api_key = api_key or os.getenv("LLM_API_KEY", "") or os.getenv("OPENROUTER_API_KEY", "")
    base_url = base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

    if provider not in PROVIDERS:
        raise ValueError(f"Unknown LLM provider: {provider}. Choose from: {list(PROVIDERS.keys())}")

    # Lazy import to avoid loading all providers
    if provider == "openai":
        from .openai import OpenAIClient

        return OpenAIClient(model=model, api_key=api_key, base_url=base_url, **kwargs)
    elif provider == "anthropic":
        from .anthropic import AnthropicClient

        return AnthropicClient(model=model, api_key=api_key, **kwargs)
    elif provider == "ollama":
        from .ollama import OllamaClient

        return OllamaClient(model=model, base_url=base_url, **kwargs)
    elif provider == "litellm":
        from .litellm import LiteLLMClient

        return LiteLLMClient(model=model, api_key=api_key, **kwargs)
    elif provider == "openrouter":
        from .openrouter import OpenRouterClient

        return OpenRouterClient(model=model, api_key=api_key, **kwargs)

    raise ValueError(f"Provider {provider} not implemented")


def create_default_client(**kwargs) -> BaseLLMClient:
    """Create client from environment defaults."""
    return create_client(**kwargs)
