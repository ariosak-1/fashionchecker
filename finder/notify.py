"""Optional alerts after the daily run, via a Telegram bot.
Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID to switch them on."""
import os

import requests

LABEL = {"exact": "Exact match", "same_collection": "Same collection"}


def send(look_name: str, records: list[dict]):
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    hits = [r for r in records if r.get("verdict") in LABEL]
    if not (token and chat and hits):
        return
    lines = [f"New finds for {look_name}:"]
    for r in hits[:10]:
        lines.append(f"{LABEL[r['verdict']]} · {r['source']} · {r.get('price') or 'price on page'}\n{r['url']}")
    requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                  json={"chat_id": chat, "text": "\n\n".join(lines), "disable_web_page_preview": False}, timeout=20)
