"""Send task completion or failure notifications to Telegram (HTML, photos, docs, buttons) and emit EMF metrics."""

import json
import os
import re
import time
import urllib.request
from decimal import Decimal
from typing import Any

from common import config, ddb, logging as slog, telegram

logger = slog.get_logger("strata.notify")

# Default us-west-2 Fargate 1 vCPU / 2 GB per-second rate (reconciled in Phase 7 infra/costs.yaml)
FARGATE_USD_PER_SEC = float(os.environ.get("FARGATE_USD_PER_SEC", "0.0000137"))
MAX_ATTACHMENT_BYTES = 15 * 1024 * 1024  # 15 MB safety guard
_RE_PRESIGNED_S3 = re.compile(r"https?://[^\s<>\"']*s3[^\s<>\"']*amazonaws\.com/[^\s<>\"']+")


def _compact_presigned_urls(text: str, artifacts: list[dict[str, Any]]) -> str:
    """Replace giant 1200-char AWS S3 presigned URLs with neat markdown links."""
    out = text
    for art in artifacts or []:
        url = str(art.get("url", "")).strip()
        name = str(art.get("name", "artifact")).strip()
        art_type = str(art.get("type", "")).lower()
        if url and "amazonaws.com" in url and "Signature=" in url and url in out:
            label = f"View {name}" if art_type == "screenshot" else f"Download {name}"
            out = out.replace(url, f"[{label}]({url})")

    # Catch any remaining raw S3 presigned URLs not matched verbatim
    def _fallback(m: re.Match) -> str:
        raw = m.group(0)
        if "Signature=" not in raw:
            return raw
        fname = raw.split("?")[0].rsplit("/", 1)[-1] or "artifact"
        return f"[Open {fname}]({raw})"

    # Only replace bare occurrences (not already inside ](url))
    out = re.sub(r"(?<!\()https?://[^\s<>\"')]*s3[^\s<>\"')]*amazonaws\.com/[^\s<>\"')]+", _fallback, out)
    return out


def _estimate_cost_usd(metrics: dict[str, Any]) -> float:
    duration_s = float(metrics.get("duration_s", 0) or 0)
    return round(duration_s * FARGATE_USD_PER_SEC, 6)


def _emit_emf(task_id: str, success: bool, duration_s: float, tool_calls: int, cost_usd: float) -> None:
    """Emit CloudWatch Embedded Metric Format (EMF) record under namespace Strata."""
    emf = {
        "_aws": {
            "Timestamp": int(time.time() * 1000),
            "CloudWatchMetrics": [
                {
                    "Namespace": "Strata",
                    "Dimensions": [["Service"]],
                    "Metrics": [
                        {"Name": "TaskDuration", "Unit": "Seconds"},
                        {"Name": "TaskSuccess", "Unit": "Count"},
                        {"Name": "ToolCalls", "Unit": "Count"},
                        {"Name": "TaskCostUSD", "Unit": "None"},
                    ],
                }
            ],
        },
        "Service": "StrataAgent",
        "task_id": task_id,
        "TaskDuration": duration_s,
        "TaskSuccess": 1 if success else 0,
        "ToolCalls": tool_calls,
        "TaskCostUSD": cost_usd,
    }
    print(json.dumps(emf))


def _format_success_message(answer: str, artifacts: list[dict[str, Any]]) -> str:
    msg = _compact_presigned_urls((answer or "(empty response)").strip(), artifacts)
    extra_links = []
    for art in artifacts or []:
        url = str(art.get("url", "")).strip()
        name = str(art.get("name", "artifact")).strip()
        art_type = str(art.get("type", "")).lower()
        if not url or url in msg:
            continue
        if art_type == "site":
            extra_links.append(f"- Live Website: {url}")
        elif art_type == "file":
            extra_links.append(f"- [Download {name}]({url})")
    if extra_links:
        msg += "\n\nLinks:\n" + "\n".join(extra_links)
    return msg


def _build_inline_keyboard(artifacts: list[dict[str, Any]]) -> dict[str, Any] | None:
    buttons: list[list[dict[str, str]]] = []
    for art in artifacts or []:
        art_type = str(art.get("type", "")).lower()
        url = str(art.get("url", "")).strip()
        name = str(art.get("name", "Open Link")).strip()
        if art_type == "site" and url.startswith("http"):
            buttons.append([{"text": "Open Live Website", "url": url}])
        elif art_type == "file" and url.startswith("http"):
            buttons.append([{"text": f"Download {name}", "url": url}])
    dash_url = os.environ.get("DASHBOARD_URL", "").strip()
    if dash_url:
        buttons.append([{"text": "Open Strata Dashboard", "url": dash_url}])
    return {"inline_keyboard": buttons} if buttons else None


def _send_artifact_media(bot_token: str, chat_id: str, artifacts: list[dict[str, Any]]) -> None:
    """Best-effort delivery of screenshots as Telegram photos and files (.xlsx/.csv) as documents."""
    for art in artifacts or []:
        art_type = str(art.get("type", "")).lower()
        url = str(art.get("url", "")).strip()
        name = str(art.get("name", "artifact")).strip()
        if not url.startswith("http") or art_type == "site":
            continue
        try:
            with urllib.request.urlopen(url, timeout=15) as resp:
                raw = resp.read(MAX_ATTACHMENT_BYTES + 1)
            if not raw or len(raw) > MAX_ATTACHMENT_BYTES:
                continue
            if art_type == "screenshot" or name.lower().endswith((".png", ".jpg", ".jpeg")):
                telegram.send_photo(bot_token, chat_id, raw, filename=name, caption=f"Screenshot: {name}")
            elif art_type == "file":
                telegram.send_document(bot_token, chat_id, raw, filename=name, caption=f"Artifact: {name}")
        except Exception as exc:
            slog.log_event(logger, "notify_media_skip", name=name, error=str(exc))


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Notify user on Telegram for task success or failure and record cost/EMF metrics."""
    task_id = event["task_id"]
    chat_id = str(event["chat_id"])
    ok = bool(event.get("ok", True))

    bot_token = config.get_telegram_secret()["bot_token"]
    tbl = ddb._ddb_resource().Table(ddb.TASKS_TABLE)
    item = tbl.get_item(Key={"task_id": task_id}).get("Item") or {}
    status_msg_id = item.get("status_message_id")

    if not ok:
        _emit_emf(task_id=task_id, success=False, duration_s=0.0, tool_calls=0, cost_usd=0.0)
        if chat_id != "manual" and not chat_id.startswith("eval-"):
            if status_msg_id:
                telegram.edit_message(
                    bot_token,
                    chat_id,
                    int(status_msg_id),
                    f"<b>Strata</b> task <code>{task_id[:8]}</code> failed.",
                )
            telegram.send_message(
                bot_token,
                chat_id,
                f"Sorry, task <code>{task_id}</code> failed or timed out. Check /status or try again.",
                parse_mode="HTML",
            )
        slog.log_event(logger, "notify_failed_sent", task_id=task_id, chat_id=chat_id)
        return {"notified": True, "ok": False}

    answer = str(item.get("answer") or "(no answer returned)")
    artifacts = item.get("artifacts") or []
    metrics = item.get("metrics") or {}
    prompt = str(item.get("prompt") or event.get("prompt") or "")

    duration_s = float(metrics.get("duration_s", 0) or 0)
    tool_calls = int(metrics.get("tool_calls", 0) or 0)
    cost_usd = _estimate_cost_usd(metrics)

    # Store estimated cost on the task row for Phase 7 /cost aggregation
    tbl.update_item(
        Key={"task_id": task_id},
        UpdateExpression="SET estimated_cost_usd = :c, updated_at = :u",
        ExpressionAttributeValues={
            ":c": Decimal(str(cost_usd)),
            ":u": ddb.utc_now_iso(),
        },
    )

    if prompt and chat_id != "manual" and not chat_id.startswith("eval-"):
        ddb.append_turn(chat_id, "user", prompt)
        ddb.append_turn(chat_id, "assistant", answer[:2000])

    reply_raw = _format_success_message(answer, artifacts)
    reply_html = telegram.markdown_to_telegram_html(reply_raw)
    reply_markup = _build_inline_keyboard(artifacts)

    if chat_id != "manual" and not chat_id.startswith("eval-"):
        if status_msg_id:
            telegram.edit_message(
                bot_token,
                chat_id,
                int(status_msg_id),
                f"<b>Strata</b> finished <code>{task_id[:8]}</code> in {duration_s:.1f}s ({tool_calls} tools, ~${cost_usd:.4f}).",
            )
        telegram.send_message(
            bot_token,
            chat_id,
            reply_html,
            parse_mode="HTML",
            reply_markup=reply_markup,
        )
        _send_artifact_media(bot_token, chat_id, artifacts)

    _emit_emf(
        task_id=task_id,
        success=True,
        duration_s=duration_s,
        tool_calls=tool_calls,
        cost_usd=cost_usd,
    )
    slog.log_event(
        logger,
        "notify_success_sent",
        task_id=task_id,
        chat_id=chat_id,
        duration_s=duration_s,
        cost_usd=cost_usd,
    )
    return {"notified": True, "ok": True, "cost_usd": cost_usd}
