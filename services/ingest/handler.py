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


def _handle_command(
    cmd: str,
    rest: str,
    chat_id: str | int,
    bot_token: str,
    dashboard_url: str = "",
) -> None:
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
                "<b>Strata Commands</b>\n"
                "/start — check bot status\n"
                "/help — show commands\n"
                "/live — watch &amp; take over the live browser for your latest task\n"
                "/reply &lt;text&gt; — answer a paused agent or send instructions\n"
                "/stop — drop / cancel your currently running task\n"
                "/status — latest task state\n"
                "/dashboard — open live web control plane\n"
                "/schedule HH:MM &lt;prompt&gt; — daily task (Asia/Karachi)\n"
                "/schedules — list active schedules\n"
                "/unschedule &lt;id&gt; — remove schedule\n"
                "/cost — today's estimated spend"
            ),
            parse_mode="HTML",
        )
        return
    if cmd == "/live":
        latest = ddb.get_latest_task_for_chat(chat_id)
        if not latest:
            telegram.send_message(bot_token, chat_id, "No tasks recorded yet.")
            return
        base = dashboard_url.rsplit("/dashboard", 1)[0] if dashboard_url else ""
        live_link = f"{base}/live/{latest['task_id']}" if base else ""
        if not live_link:
            telegram.send_message(bot_token, chat_id, f"Latest task: {latest['task_id']} ({latest['status']})")
            return
        telegram.send_message(
            bot_token,
            chat_id,
            f"<b>Live Cloud Browser</b> — task <code>{latest['task_id'][:8]}</code> ({latest['status']})\n{live_link}",
            parse_mode="HTML",
            reply_markup={"inline_keyboard": [[{"text": "Watch & Take Over Live Browser", "url": live_link}]]},
        )
        return
    if cmd == "/stop":
        tid = ddb.request_cancel_task(chat_id)
        if not tid:
            telegram.send_message(bot_token, chat_id, "No active running task to stop.")
        else:
            telegram.send_message(
                bot_token,
                chat_id,
                f"Stop signal sent to task <code>{tid[:8]}</code>. Shutting down sandbox...",
                parse_mode="HTML",
            )
        return
    if cmd == "/dashboard":
        dash_url = dashboard_url or os.environ.get("DASHBOARD_URL", "").strip()
        if not dash_url:
            telegram.send_message(bot_token, chat_id, "Dashboard URL is not configured.")
            return
        telegram.send_message(
            bot_token,
            chat_id,
            f"<b>Strata Live Dashboard</b>\n{dash_url}",
            parse_mode="HTML",
            reply_markup={"inline_keyboard": [[{"text": "Open Strata Dashboard", "url": dash_url}]]},
        )
        return
    if cmd == "/reply":
        if not rest.strip():
            telegram.send_message(bot_token, chat_id, "Usage: /reply <your instruction or code>")
            return
        tid = ddb.save_human_reply(chat_id, rest.strip())
        if not tid:
            telegram.send_message(bot_token, chat_id, "No active running task waiting for a reply.")
        else:
            telegram.send_message(bot_token, chat_id, f"Sent your reply to active task {tid[:8]}.")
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
    domain = (event.get("requestContext") or {}).get("domainName") or ""
    dash_url = f"https://{domain}/dashboard" if domain else ""
    if cmd in {"/start", "/help", "/live", "/stop", "/status", "/dashboard", "/reply", "/schedule", "/schedules", "/unschedule", "/cost"}:
        _handle_command(cmd, rest, chat_id, bot_token, dashboard_url=dash_url)
        return _resp(200, {"ok": True, "command": cmd})

    # If a task is currently paused waiting for human input, route any plain message directly as its reply
    latest = ddb.get_latest_task_for_chat(chat_id)
    if latest and latest.get("status") == "WAITING_HUMAN" and not latest.get("cancel_requested"):
        tid = ddb.save_human_reply(chat_id, text)
        if tid:
            telegram.send_message(
                bot_token,
                chat_id,
                f"Got it — sent your reply to paused task <code>{tid[:8]}</code>.",
                parse_mode="HTML",
            )
            slog.log_event(logger, "ingest_auto_reply", task_id=tid, chat_id=str(chat_id))
            return _resp(200, {"ok": True, "routed_reply": tid})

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
    live_url = f"https://{domain}/live/{task_id}" if domain else ""
    markup = (
        {"inline_keyboard": [[{"text": "Watch Live Browser", "url": live_url}]]}
        if live_url
        else None
    )
    status_msg_id = telegram.send_message(
        bot_token,
        chat_id,
        f"<b>Strata</b> queued task <code>{task_id[:8]}</code>...\nLaunching isolated Fargate sandbox. Send /stop anytime to drop.",
        parse_mode="HTML",
        reply_markup=markup,
    )
    ddb.create_task(task_id=task_id, chat_id=chat_id, prompt=text, status_message_id=status_msg_id)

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
    slog.log_event(logger, "ingest_queued", task_id=task_id, chat_id=str(chat_id))
    return _resp(200, {"ok": True, "task_id": task_id})
