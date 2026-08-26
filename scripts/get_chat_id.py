import os
import requests
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not BOT_TOKEN:
    print("ERROR: TELEGRAM_BOT_TOKEN not found in .env")
    exit(1)

print(f"Bot token loaded: ...{BOT_TOKEN[-8:]}")
print()
print("Step 1: Open Telegram and search for your bot")
print("Step 2: Send any message to your bot (e.g., /start)")
print("Step 3: Press Enter here after sending the message")
input()

url = f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates"
try:
    resp = requests.get(url, timeout=10)
    data = resp.json()

    if not data.get("ok"):
        print(f"API Error: {data}")
        exit(1)

    updates = data.get("result", [])
    if not updates:
        print("No messages found. Make sure you sent a message to your bot first.")
        exit(1)

    chat_ids = set()
    for update in updates:
        msg = update.get("message") or update.get("my_chat_member", {}).get("chat")
        if msg:
            chat_id = msg.get("chat", {}).get("id") or msg.get("from", {}).get("id")
            if chat_id:
                chat_ids.add(chat_id)

    if not chat_ids:
        print("Could not extract chat ID from updates.")
        exit(1)

    print(f"\nFound chat ID(s): {chat_ids}")
    chat_id = str(list(chat_ids)[0])
    print(f"\nYour chat ID: {chat_id}")

    # Update .env file
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    with open(env_path, "r") as f:
        content = f.read()
    
    content = content.replace("TELEGRAM_CHAT_ID=paste-your-telegram-chat-id-here",
                              f"TELEGRAM_CHAT_ID={chat_id}")
    with open(env_path, "w") as f:
        f.write(content)
    
    print(f"Updated .env with chat ID!")

except Exception as e:
    print(f"Error: {e}")
