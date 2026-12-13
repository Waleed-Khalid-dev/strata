"""Lambda handler for POST /telegram webhook intake."""

import hmac
import json
import os
import uuid
from typing import Any
import boto3

from common import config, ddb, logging as slog, telegram
from scheduler_cmds import handler as sched_cmds

logger = slog.get_logger("strata.ingest")
MAX_DAILY_TASKS = int(os.environ.get("MAX_DAILY_TASKS", "30"))

_sqs = None


def _get_sqs():
    global _sqs
    if _sqs is None:
        _sqs = boto3.client("sqs", region_name=config.REGION)
    return _sqs


def _resp(status: int, body: dict[str, Any]) -> dict[str, Any]:
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def _header(event: dict[str, Any], name: str) -> str:
    headers = event.get("headers") or {}
    target = name.lower()
    for key, val in headers.items():
        if key.lower() == target:
            return val or ""
    return ""


def _handle_command(cmd: str, rest: str, chat_id: str | int, bot_token: str) -> None:
    if cmd == "/start":
        telegram.send_message(
            bot_token,
            chat_id,
            "Strata online. Send any task, or /help for commands.",
        )
        return
    if cmd == "/help":
        telegram.send_message(
            bot_token,
            chat_id,
            (
                "Commands:\n"
                "/start - check bot status\n"
                "/help - show commands\n"
                "/status - latest task state\n"
                "/schedule HH:MM <prompt> - daily task (Asia/Karachi)\n"
                "/schedules - list active schedules\n"
                "/unschedule <id> - remove schedule\n"
                "/cost - today's estimated spend"
            ),
        )
        return
    if cmd == "/status":
        latest = ddb.get_latest_task_for_chat(chat_id)
        if not latest:
            telegram.send_message(bot_token, chat_id, "No tasks recorded yet.")
            return
        telegram.send_message(
            bot_token,
            chat_id,
            f"Latest task: {latest['task_id']}\nStatus: {latest['status']}\nCreated: {latest['created_at']}",
        )
        return
    if cmd == "/schedule":
        telegram.send_message(bot_token, chat_id, sched_cmds.handle_schedule(chat_id, rest))
        return
    if cmd == "/schedules":
        telegram.send_message(bot_token, chat_id, sched_cmds.handle_list_schedules(chat_id))
        return
    if cmd == "/unschedule":
        telegram.send_message(bot_token, chat_id, sched_cmds.handle_unschedule(chat_id, rest))
        return
    if cmd == "/cost":
        count, usd = ddb.get_today_spend_summary(chat_id)
        telegram.send_message(
            bot_token,
            chat_id,
            f"Today's usage (UTC): {count} task(s), estimated AWS Fargate cost ~${usd:.4f} (Gemini free tier $0.00).",
        )


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Validate Telegram webhook update, dedupe, check allowlist, and enqueue."""
    secret = config.get_telegram_secret()
    expected_secret = secret.get("webhook_secret", "")
    provided_secret = _header(event, "X-Telegram-Bot-Api-Secret-Token")
    if not expected_secret or not hmac.compare_digest(provided_secret, expected_secret):
        slog.log_event(logger, "ingest_forbidden")
        return _resp(403, {"error": "forbidden"})

    try:
        update = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        slog.log_event(logger, "ingest_bad_json")
        return _resp(200, {"ok": True, "ignored": "bad_json"})

    update_id = update.get("update_id")
    message = update.get("message")
    if update_id is None or not isinstance(message, dict):
        return _resp(200, {"ok": True, "ignored": "non_message"})

    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    text = (message.get("text") or "").strip()
    if chat_id is None or not text:
        return _resp(200, {"ok": True, "ignored": "empty_or_no_chat"})

    bot_token = secret["bot_token"]
    allowed = config.get_allowed_chat_ids()
    if str(chat_id) not in allowed:
        slog.log_event(logger, "ingest_unauthorized_chat", chat_id=str(chat_id))
        telegram.send_message(
            bot_token,
            chat_id,
            f"Not authorized. Your chat id is {chat_id}",
        )
        return _resp(200, {"ok": True, "authorized": False})

    if not ddb.claim_update_id(update_id):
        slog.log_event(logger, "ingest_duplicate", update_id=str(update_id))
        return _resp(200, {"ok": True, "duplicate": True})

    parts = text.split(None, 1)
    cmd = parts[0].lower().split("@")[0]
    rest = parts[1] if len(parts) > 1 else ""
    if cmd in {"/start", "/help", "/status", "/schedule", "/schedules", "/unschedule", "/cost"}:
        _handle_command(cmd, rest, chat_id, bot_token)
        return _resp(200, {"ok": True, "command": cmd})

    allowed_today, count_today = ddb.increment_daily_count(chat_id, max_daily=MAX_DAILY_TASKS)
    if not allowed_today:
        telegram.send_message(
            bot_token,
            chat_id,
            f"Daily task cap reached ({MAX_DAILY_TASKS}/day). Try again tomorrow.",
        )
        slog.log_event(logger, "ingest_daily_cap", chat_id=str(chat_id), count=count_today)
        return _resp(200, {"ok": True, "capped": True})

    task_id = str(uuid.uuid4())
    ddb.create_task(task_id=task_id, chat_id=chat_id, prompt=text)

    queue_url = os.environ["TASKS_QUEUE_URL"]
    _get_sqs().send_message(
        QueueUrl=queue_url,
        MessageBody=json.dumps(
            {
                "task_id": task_id,
                "chat_id": str(chat_id),
                "text": text,
            }
        ),
    )
    telegram.send_message(bot_token, chat_id, "Working on it...")
    slog.log_event(logger, "ingest_queued", task_id=task_id, chat_id=str(chat_id))
    return _resp(200, {"ok": True, "task_id": task_id})
