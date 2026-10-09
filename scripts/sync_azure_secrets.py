"""Sync explicitly supported backend secrets from local .env without logging values."""

import json
import os
import subprocess
import tempfile
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
AZ = "C:/Program Files/Microsoft SDKs/Azure/CLI2/wbin/az.cmd"
KEYS = {
    "JWT_SECRET_KEY", "SECRET_KEY", "POSTGRES_PASSWORD", "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_BOT_USERNAME", "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET",
    "OPENROUTER_API_KEY", "LLM_API_KEY", "APIFY_TOKEN", "SMTP_PASSWORD",
    "SMTP_USER", "R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY",
    "R2_BUCKET_NAME",
}


def azure(*args):
    result = subprocess.run([AZ, *args], capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError("Azure operation failed; secret output has been suppressed")
    return result.stdout


def main():
    settings = {k: v for k, v in dotenv_values(ROOT / ".env").items() if k in KEYS and v}
    if not settings:
        raise RuntimeError("No supported secrets configured in .env")
    output = ROOT / ".azure-deploy"
    output.mkdir(exist_ok=True)
    task_path = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".json", dir=output, delete=False) as file:
            json.dump(settings, file)
            task_path = file.name
        azure("webapp", "config", "appsettings", "set", "-g", "careeros-free-demo", "-n", "careeros", "--settings", "@" + task_path, "-o", "none")
        remote = json.loads(azure("webapp", "config", "appsettings", "list", "-g", "careeros-free-demo", "-n", "careeros", "-o", "json"))
        configured = {entry["name"]: entry["value"] for entry in remote}
        if any(configured.get(k) != v for k, v in settings.items()):
            raise RuntimeError("Secret verification failed; values have been suppressed")
        if configured.get("FREE_DEMO") != "true" or configured.get("BILLING_ENABLED") != "false":
            raise RuntimeError("Unexpected demo configuration; check deployment settings")
        print("Verified Azure backend settings: " + ", ".join(sorted(settings)))
        print("Free-demo and billing restrictions remain enabled.")
    finally:
        if task_path:
            os.unlink(task_path)


if __name__ == "__main__":
    main()
