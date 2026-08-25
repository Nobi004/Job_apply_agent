#!/usr/bin/env python3
"""
Setup Apify token for YC WAS scraper.
Get token from: https://console.apify.com/account/integrations
"""
import json
from pathlib import Path

CONFIG_PATH = Path(__file__).parent.parent / "config" / "settings.json"


def setup_apify():
    print("\n=== Apify Token Setup ===")
    print("1. Go to https://console.apify.com/account/integrations")
    print("2. Copy your API Token")
    print("3. Paste below\n")

    token = input("Apify API Token: ").strip()

    if not token:
        print("No token entered. Skipping.")
        return

    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        config = json.load(f)

    config["apify"]["token"] = token

    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)

    print(f"\nToken saved to {CONFIG_PATH}")


if __name__ == "__main__":
    setup_apify()
