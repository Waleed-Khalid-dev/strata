"""Temporary Phase 2 SQS Lambda worker calling Gemini Flash-Lite via OpenAI-compat API."""

import json
import os
import urllib.request
from typing import Any

from common import config, ddb, logging as slog, telegram

logger = slog.get_logger("strata.worker_v0")

GEMINI_CHAT_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
DEFAULT_MODEL = "gemini-3.5-flash-lite"


def _build_chat_messages(history: list[dict[str, str]], current_text: str) -> list[dict[str, str]]:
    """Build OpenAI-compatible chat messages from recent turns + current user message."""
    messages: list[dict[str, str]] = [
        {
            "role": "system",
            "content": "You are Strata, a concise helpful AI assistant replying on Telegram.",
        }
    ]
    for turn in history:
        role = turn.get("role", "user")
        text = (turn.get("text") or "").strip()
        if role in {"user", "assistant"} and text:
            messages.append({"role": role, "content": text})
    messages.append({"role": "user", "content": current_text})
    return messages


def _call_gemini(api_key: str, model: str, messages: list[dict[str, str]], timeout: int = 45) -> str:
    body = json.dumps(
        {
            "model": model,
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": 2048,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        GEMINI_CHAT_URL,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    choices = data.get("choices") or []
    if not choices:
        return "(no response)"
    return (choices[0].get("message", {}).get("content") or "").strip() or "(no response)"


def _mark_task_done(task_id: str) -> None:
    tbl = ddb._ddb_resource().Table(ddb.TASKS_TABLE)
    tbl.update_item(
        Key={"task_id": task_id},
        UpdateExpression="SET #s = :s, updated_at = :u",
        ExpressionAttributeNames={"#s": "status"},
        ExpressionAttributeValues={":s": "DONE", ":u": ddb.utc_now_iso()},
    )


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Process queued Telegram prompts with Gemini Flash-Lite and reply via Telegram."""
    bot_token = config.get_telegram_secret()["bot_token"]
    llm_secret = config.get_llm_secret()
    api_key = llm_secret["api_key"]
    model = os.environ.get("LLM_MODEL") or DEFAULT_MODEL
    processed = 0

    for record in event.get("Records", []):
        payload = json.loads(record["body"])
        task_id = payload["task_id"]
        chat_id = payload["chat_id"]
        text = payload["text"]

        history = ddb.get_recent_turns(chat_id, limit=10)
        messages = _build_chat_messages(history, text)
        reply = _call_gemini(api_key=api_key, model=model, messages=messages)

        ddb.append_turn(chat_id, "user", text)
        ddb.append_turn(chat_id, "assistant", reply)
        _mark_task_done(task_id)
        telegram.send_message(bot_token, chat_id, reply)

        slog.log_event(logger, "worker_v0_replied", task_id=task_id, chat_id=str(chat_id), model=model)
        processed += 1

    return {"processed": processed}
