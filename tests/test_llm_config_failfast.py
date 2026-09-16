"""REL-011: production fail-fast for OpenRouter key / explicit Ollama endpoint.

Fresh Settings per test (get_settings.cache_clear) — mirrors the
fresh-process probe requirement (lru_cache). Each test chdirs to an empty
tmp dir so the repo-root `.env` (read by pydantic-settings' dotenv source,
which bypasses os.environ) cannot leak in — e.g. POSTGRES_PASSWORD has no
Settings field and extra="forbid" would reject it.
"""

import pytest

from src.config import Settings, get_settings

PROD_BASE = {
    "ENVIRONMENT": "production",
    "DATABASE_URL": "postgresql://u:p@localhost:5432/db",
    "JWT_SECRET_KEY": "0123456789abcdef0123456789abcdef",
    "SECRET_KEY": "fedcba9876543210fedcba9876543210",
    # DEP-007: prod requires R2 storage — dummy creds keep these tests
    # focused on LLM fail-fast (not storage).
    "STORAGE_BACKEND": "r2",
    "R2_ACCOUNT_ID": "dummy-account",
    "R2_ACCESS_KEY_ID": "dummy-key",
    "R2_SECRET_ACCESS_KEY": "dummy-secret",
    "R2_BUCKET_NAME": "dummy-bucket",
}


def _make(monkeypatch, tmp_path, **overrides):
    monkeypatch.chdir(tmp_path)  # isolate from repo-root .env file
    env = dict(PROD_BASE)
    env.update(overrides)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    for k in ("LLM_API_KEY", "OPENROUTER_API_KEY", "OLLAMA_BASE_URL"):
        if k not in overrides:
            monkeypatch.delenv(k, raising=False)
    get_settings.cache_clear()
    return Settings()


def test_production_openrouter_without_any_key_fails_fast(monkeypatch, tmp_path):
    with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
        _make(
            monkeypatch,
            tmp_path,
            LLM_PROVIDER="openrouter",
            LLM_API_KEY="",
            OPENROUTER_API_KEY="",
        )


def test_production_openrouter_key_boots(monkeypatch, tmp_path):
    s = _make(
        monkeypatch,
        tmp_path,
        LLM_PROVIDER="openrouter",
        LLM_MODEL="openai/gpt-4o-mini",
        LLM_API_KEY="",
        OPENROUTER_API_KEY="dummy",
    )
    assert s.llm_provider == "openrouter"


def test_production_ollama_default_url_fails_fast(monkeypatch, tmp_path):
    with pytest.raises(ValueError, match="OLLAMA_BASE_URL"):
        _make(
            monkeypatch,
            tmp_path,
            LLM_PROVIDER="ollama",
            OLLAMA_BASE_URL="http://localhost:11434",
        )


def test_production_ollama_explicit_url_boots(monkeypatch, tmp_path):
    s = _make(
        monkeypatch,
        tmp_path,
        LLM_PROVIDER="ollama",
        OLLAMA_BASE_URL="http://ollama:11434",
    )
    assert s.llm_provider == "ollama"


def test_production_openai_without_key_fails_fast(monkeypatch, tmp_path):
    with pytest.raises(ValueError, match="LLM_API_KEY is required"):
        _make(
            monkeypatch,
            tmp_path,
            LLM_PROVIDER="openai",
            LLM_API_KEY="",
        )


def test_development_without_keys_boots(monkeypatch, tmp_path):
    s = _make(
        monkeypatch,
        tmp_path,
        ENVIRONMENT="development",
        LLM_PROVIDER="openrouter",
        LLM_API_KEY="",
        OPENROUTER_API_KEY="",
    )
    assert s.llm_provider == "openrouter"
    s2 = _make(
        monkeypatch,
        tmp_path,
        ENVIRONMENT="development",
        LLM_PROVIDER="ollama",
        OLLAMA_BASE_URL="http://localhost:11434",
    )
    assert s2.llm_provider == "ollama"
