"""Temporary Phase 2 SQS Lambda worker calling Bedrock Nova 2 Lite."""

import json
import os
from typing import Any
import boto3

from common import config, ddb, logging as slog, telegram

logger = slog.get_logger("strata.worker_v0")

MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "us.amazon.nova-2-lite-v1:0")
_bedrock = None


def _get_bedrock():
    global _bedrock
    if _bedrock is None:
        _bedrock = boto3.client("bedrock-runtime", region_name=config.REGION)
    return _bedrock


def _build_converse_messages(history: list[dict[str, str]], current_text: str) -> list[dict[str, Any]]:
    """Convert stored turns + current prompt into valid alternating Converse messages."""
    raw = [*history, {"role": "user", "text": current_text}]
    merged: list[dict[str, Any]] = []
    for turn in raw:
        role = turn.get("role", "user")
        text = (turn.get("text") or "").strip()
        if not text:
            continue
        if not merged and role != "user":
            continue
        if merged and merged[-1]["role"] == role:
            merged[-1]["content"][0]["text"] += f"\n{text}"
        else:
            merged.append({"role": role, "content": [{"text": text}]})
    return merged


def _mark_task_done(task_id: str) -> None:
    tbl = ddb._ddb_resource().Table(ddb.TASKS_TABLE)
    tbl.update_item(
        Key={"task_id": task_id},
        UpdateExpression="SET #s = :s, updated_at = :u",
        ExpressionAttributeNames={"#s": "status"},
        ExpressionAttributeValues={":s": "DONE", ":u": ddb.utc_now_iso()},
    )


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Process queued Telegram prompts with Nova 2 Lite and reply via Telegram."""
    bot_token = config.get_telegram_secret()["bot_token"]
    processed = 0

    for record in event.get("Records", []):
        payload = json.loads(record["body"])
        task_id = payload["task_id"]
        chat_id = payload["chat_id"]
        text = payload["text"]

        history = ddb.get_recent_turns(chat_id, limit=10)
        messages = _build_converse_messages(history, text)

        resp = _get_bedrock().converse(
            modelId=MODEL_ID,
            messages=messages,
            system=[{"text": "You are Strata, a concise helpful AI assistant replying on Telegram."}],
            inferenceConfig={"temperature": 0.2, "maxTokens": 2048},
        )
        blocks = resp.get("output", {}).get("message", {}).get("content", [])
        reply = "\n".join(b["text"] for b in blocks if "text" in b).strip() or "(no response)"

        ddb.append_turn(chat_id, "user", text)
        ddb.append_turn(chat_id, "assistant", reply)
        _mark_task_done(task_id)
        telegram.send_message(bot_token, chat_id, reply)

        slog.log_event(logger, "worker_v0_replied", task_id=task_id, chat_id=str(chat_id))
        processed += 1

    return {"processed": processed}
