import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings

BASE_DIR = Path(__file__).parent.parent
CONFIG_PATH = BASE_DIR / "config" / "settings.json"

VERSION = "0.2.0"

# Load .env from project root
load_dotenv(BASE_DIR / ".env")


class Settings(BaseSettings):
    """Typed, validated application settings from environment variables."""

    # App
    debug: bool = Field(False, alias="DEBUG")
    secret_key: str = Field("", alias="SECRET_KEY")
    environment: str = Field("development", alias="ENVIRONMENT")

    # Database
    database_url: str = Field("sqlite:///data/careeros.db", alias="DATABASE_URL")
    db_pool_size: int = Field(5, alias="DB_POOL_SIZE")
    db_max_overflow: int = Field(10, alias="DB_MAX_OVERFLOW")
    db_pool_timeout: int = Field(30, alias="DB_POOL_TIMEOUT")
    db_pool_recycle: int = Field(1800, alias="DB_POOL_RECYCLE")

    # JWT Auth
    jwt_secret_key: str = Field("", alias="JWT_SECRET_KEY")
    access_token_expire_minutes: int = Field(60, alias="ACCESS_TOKEN_EXPIRE_MINUTES")

    # Telegram
    telegram_enabled: bool = Field(False, alias="TELEGRAM_ENABLED")
    telegram_bot_token: str = Field("", alias="TELEGRAM_BOT_TOKEN")
    telegram_bot_username: str = Field("", alias="TELEGRAM_BOT_USERNAME")

    # Google OAuth
    google_client_id: str = Field("", alias="GOOGLE_CLIENT_ID")
    google_client_secret: str = Field("", alias="GOOGLE_CLIENT_SECRET")
    google_redirect_uri: str = Field("", alias="GOOGLE_REDIRECT_URI")
    frontend_url: str = Field("http://localhost:3000", alias="FRONTEND_URL")

    # CORS
    cors_origins: str = Field("http://localhost:3000", alias="CORS_ORIGINS")

    # LLM
    llm_provider: str = Field("ollama", alias="LLM_PROVIDER")
    llm_model: str = Field("", alias="LLM_MODEL")
    openrouter_api_key: str = Field("", alias="OPENROUTER_API_KEY")
    ollama_base_url: str = Field("http://localhost:11434", alias="OLLAMA_BASE_URL")
    llm_api_key: str = Field("", alias="LLM_API_KEY")
    llm_max_tokens: int = Field(2000, alias="LLM_MAX_TOKENS")
    llm_temperature: float = Field(0.7, alias="LLM_TEMPERATURE")
    llm_daily_budget: float = Field(5.0, alias="LLM_DAILY_BUDGET")
    llm_cache_enabled: bool = Field(True, alias="LLM_CACHE_ENABLED")

    # Apify
    apify_token: str = Field("", alias="APIFY_TOKEN")

    # Email (optional)
    smtp_host: str = Field("smtp.gmail.com", alias="SMTP_HOST")
    smtp_port: int = Field(587, alias="SMTP_PORT")
    smtp_user: str = Field("", alias="SMTP_USER")
    smtp_password: str = Field("", alias="SMTP_PASSWORD")
    email_from: str = Field("", alias="EMAIL_FROM")

    # Monitoring
    sentry_dsn: str = Field("", alias="SENTRY_DSN")
    redis_url: str = Field("redis://localhost:6379/0", alias="REDIS_URL")

    # Logging
    log_json: bool = Field(False, alias="LOG_JSON")
    log_level: str = Field("INFO", alias="LOG_LEVEL")
    log_file: Optional[str] = Field(None, alias="LOG_FILE")

    # Storage (DEP-007: local dev/tests, R2 prod)
    storage_backend: str = Field("local", alias="STORAGE_BACKEND")
    r2_account_id: str = Field("", alias="R2_ACCOUNT_ID")
    r2_access_key_id: str = Field("", alias="R2_ACCESS_KEY_ID")
    r2_secret_access_key: str = Field("", alias="R2_SECRET_ACCESS_KEY")
    r2_bucket_name: str = Field("", alias="R2_BUCKET_NAME")
    r2_endpoint: str = Field("", alias="R2_ENDPOINT")

    # Frontend
    next_public_api_url: str = Field("/api", alias="NEXT_PUBLIC_API_URL")
    frontend_port: int = Field(3000, alias="FRONTEND_PORT")

    # Billing / payments (free-mode kill switch — reversible, no deletions)
    billing_enabled: bool = Field(False, alias="BILLING_ENABLED")

    # Single-user Node CV generator; off until the CV builder is rebuilt (C6)
    legacy_resume_generator_enabled: bool = Field(False, alias="LEGACY_RESUME_GENERATOR_ENABLED")

    model_config = {"env_file": ".env", "extra": "ignore", "populate_by_name": True}

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_jwt_secret(cls, v: str, info) -> str:
        """Fail fast if JWT_SECRET_KEY is not set in production."""
        env = info.data.get("environment", "development")
        if env == "production" and (not v or v == ""):
            raise ValueError("JWT_SECRET_KEY is required in production")
        return v

    @field_validator("secret_key")
    @classmethod
    def validate_secret_key(cls, v: str, info) -> str:
        """Fail fast if SECRET_KEY is not set in production."""
        env = info.data.get("environment", "development")
        if env == "production" and (not v or v == ""):
            raise ValueError("SECRET_KEY is required in production")
        return v

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, v: str, info) -> str:
        """Validate database URL for production."""
        env = info.data.get("environment", "development")
        if env == "production":
            if not v or v == "":
                raise ValueError("DATABASE_URL is required in production")
            if "sqlite" in v.lower():
                import logging

                logging.getLogger("careeros.config").warning(
                    "SQLite is not recommended for production. Use PostgreSQL."
                )
        return v

    @field_validator("llm_api_key")
    @classmethod
    def validate_llm_api_key(cls, v: str, info) -> str:
        """Fail fast if LLM API key / endpoint is missing for the production provider."""
        env = info.data.get("environment", "development")
        provider = info.data.get("llm_provider", "ollama")
        if env == "production" and provider in {"openai", "anthropic"} and not v:
            raise ValueError(f"LLM_API_KEY is required in production when using {provider}")
        openrouter_key = info.data.get("openrouter_api_key", "")
        if env == "production" and provider in {"openrouter", "litellm"} and not (v or openrouter_key):
            raise ValueError(
                "OPENROUTER_API_KEY (or LLM_API_KEY) is required in production when using openrouter/litellm"
            )
        if (
            env == "production"
            and provider == "ollama"
            and info.data.get("ollama_base_url", "") in ("", "http://localhost:11434")
        ):
            raise ValueError(
                "OLLAMA_BASE_URL must point at an explicitly reachable endpoint in production (or switch LLM_PROVIDER to openrouter)"
            )
        return v

    @field_validator("storage_backend")
    @classmethod
    def validate_storage_backend(cls, v: str) -> str:
        """Normalize + allowlist (cross-field prod check lives in model validator)."""
        v = (v or "local").lower()
        if v not in {"local", "r2"}:
            raise ValueError("STORAGE_BACKEND must be 'local' or 'r2'")
        return v

    @model_validator(mode="after")
    def validate_production_storage(self) -> "Settings":
        """Fail fast if prod storage is misconfigured (DEP-007)."""
        if self.environment == "production":
            if self.storage_backend != "r2":
                # Single-host deploys (Pipra VPS) opt in to local storage explicitly.
                if os.getenv("ALLOW_LOCAL_STORAGE") != "true":
                    raise ValueError(
                        "STORAGE_BACKEND must be 'r2' in production "
                        "(or set ALLOW_LOCAL_STORAGE=true for single-host deploys)"
                    )
            else:
                missing = [
                    alias
                    for alias, val in (
                        ("R2_ACCOUNT_ID", self.r2_account_id),
                        ("R2_ACCESS_KEY_ID", self.r2_access_key_id),
                        ("R2_SECRET_ACCESS_KEY", self.r2_secret_access_key),
                        ("R2_BUCKET_NAME", self.r2_bucket_name),
                    )
                    if not val
                ]
                if missing:
                    raise ValueError(f"missing required R2 config in production: {missing}")
        return self


@lru_cache
def get_settings() -> Settings:
    """Cached singleton for validated settings."""
    return Settings()


def _get_secret(key: str, default: str = "") -> str:
    """Get a secret from environment variables. Never store secrets in settings.json."""
    return os.getenv(key, default)


@lru_cache
def load_config() -> dict:
    """Load non-sensitive configuration from settings.json.

    Secrets (API keys, tokens, passwords) are loaded from environment
    variables via load_secret(), NOT from this file.
    """
    with open(CONFIG_PATH, encoding="utf-8") as f:
        config = json.load(f)

    # Inject secrets from environment variables (never from JSON)
    telegram_secrets = {
        "enabled": os.getenv("TELEGRAM_ENABLED", "false").lower() == "true",
        "bot_token": _get_secret("TELEGRAM_BOT_TOKEN"),
        "chat_id": _get_secret("TELEGRAM_CHAT_ID"),
        "bot_username": _get_secret("TELEGRAM_BOT_USERNAME"),
    }
    config.setdefault("alerts", {})["telegram"] = telegram_secrets
    config["apify"] = {"token": _get_secret("APIFY_TOKEN")}

    # LLM configuration
    config["llm"] = {
        "provider": os.getenv("LLM_PROVIDER", "ollama"),
        "model": os.getenv("LLM_MODEL", ""),
        "api_key": _get_secret("LLM_API_KEY") or _get_secret("OPENROUTER_API_KEY"),
        "base_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        "max_tokens": int(os.getenv("LLM_MAX_TOKENS", "2000")),
        "temperature": float(os.getenv("LLM_TEMPERATURE", "0.7")),
        "daily_budget_usd": float(os.getenv("LLM_DAILY_BUDGET", "5.00")),
        "cache_enabled": os.getenv("LLM_CACHE_ENABLED", "true").lower() == "true",
    }

    return config


def get_secret(key: str, default: str = "") -> str:
    """Public accessor for secrets. Use this in new code."""
    return _get_secret(key, default)


def get_data_dir() -> Path:
    data_dir = Path('/home/careeros-demo/data') if os.getenv('FREE_DEMO') == 'true' else BASE_DIR / 'data'
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_resumes_dir() -> Path:
    d = get_data_dir() / "resumes"
    d.mkdir(exist_ok=True)
    return d


def get_cover_letters_dir() -> Path:
    d = get_data_dir() / "cover_letters"
    d.mkdir(exist_ok=True)
    return d
