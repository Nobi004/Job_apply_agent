#!/usr/bin/env python3
"""
Setup Telegram bot.
1. Open Telegram -> search @BotFather
2. Send /newbot
3. Name: Job Search Bot
4. Copy bot token
5. Send a message to your bot
6. Get chat_id from: https://api.telegram.org/bot<TOKEN>/getUpdates
"""
import json
from pathlib import Path

CONFIG_PATH = Path(__file__).parent.parent / "config" / "settings.json"


def main():
    print("\n=== Telegram Bot Setup ===\n")
    print("1. Open Telegram and search @BotFather")
    print("2. Send /newbot")
    print("3. Name: Job Search Bot")
    print("4. Copy the bot token\n")

    bot_token = input("Enter bot token: ").strip()

    print("\n5. Send any message to your bot in Telegram")
    print("6. Then visit this URL in your browser:")
    print(f"   https://api.telegram.org/bot{bot_token}/getUpdates\n")

    chat_id = input("Enter your chat_id: ").strip()

    with open(CONFIG_PATH, encoding="utf-8") as f:
        config = json.load(f)

    config["alerts"]["telegram"]["enabled"] = True
    config["alerts"]["telegram"]["bot_token"] = bot_token
    config["alerts"]["telegram"]["chat_id"] = chat_id

    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)

    print("\nTelegram bot configured successfully!")


if __name__ == "__main__":
    main()
