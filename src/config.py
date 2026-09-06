import json
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent.parent
CONFIG_PATH = BASE_DIR / "config" / "settings.json"
USER_DATA_PATH = BASE_DIR / "user_data.json"

VERSION = "10.0.0"

# Load .env from project root
load_dotenv(BASE_DIR / ".env")


def _get_secret(key: str, default: str = "") -> str:
    """Get a secret from environment variables. Never store secrets in settings.json."""
    return os.getenv(key, default)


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


def load_user_data() -> dict:
    with open(USER_DATA_PATH, encoding="utf-8") as f:
        return json.load(f)


def get_data_dir() -> Path:
    data_dir = BASE_DIR / "data"
    data_dir.mkdir(exist_ok=True)
    return data_dir


def get_resumes_dir() -> Path:
    d = get_data_dir() / "resumes"
    d.mkdir(exist_ok=True)
    return d


def get_cover_letters_dir() -> Path:
    d = get_data_dir() / "cover_letters"
    d.mkdir(exist_ok=True)
    return d
