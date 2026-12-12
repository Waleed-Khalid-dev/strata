"""Telegram Bot API helper using Python stdlib HTTP client."""

import json
import urllib.error
import urllib.request

TELEGRAM_MAX_LEN = 4096


def chunk_text(text: str, limit: int = TELEGRAM_MAX_LEN) -> list[str]:
    """Split text into chunks of at most `limit` characters."""
    if not text:
        return ["(empty response)"]
    if len(text) <= limit:
        return [text]

    chunks: list[str] = []
    remaining = text
    while remaining:
        if len(remaining) <= limit:
            chunks.append(remaining)
            break
        split_at = remaining.rfind("\n", 0, limit)
        if split_at <= 0:
            split_at = limit
        chunks.append(remaining[:split_at])
        remaining = remaining[split_at:].lstrip("\n")
    return chunks


def send_message(bot_token: str, chat_id: str | int, text: str, timeout: int = 8) -> None:
    """Send a Telegram message, splitting across chunks if > 4096 characters."""
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    for part in chunk_text(text):
        body = json.dumps({"chat_id": chat_id, "text": part}).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status >= 400:
                raise RuntimeError(f"Telegram sendMessage failed with HTTP {resp.status}")
