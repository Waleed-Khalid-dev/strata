"""Send task completion or failure notifications to Telegram and emit CloudWatch EMF metrics."""

import json
import os
import time
from typing import Any

from common import config, ddb, logging as slog, telegram

logger = slog.get_logger("strata.notify")

# Default us-west-2 Fargate 1 vCPU / 2 GB per-second rate (reconciled in Phase 7 infra/costs.yaml)
FARGATE_USD_PER_SEC = float(os.environ.get("FARGATE_USD_PER_SEC", "0.0000137"))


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
    msg = (answer or "(empty response)").strip()
    extra_links = []
    for art in artifacts or []:
        url = str(art.get("url", "")).strip()
        name = str(art.get("name", "artifact")).strip()
        if url and url not in msg:
            extra_links.append(f"- {name}: {url}")
    if extra_links:
        msg += "\n\nArtifacts:\n" + "\n".join(extra_links)
    return msg


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Notify user on Telegram for task success or failure and record cost/EMF metrics."""
    task_id = event["task_id"]
    chat_id = str(event["chat_id"])
    ok = bool(event.get("ok", True))

    bot_token = config.get_telegram_secret()["bot_token"]

    if not ok:
        _emit_emf(task_id=task_id, success=False, duration_s=0.0, tool_calls=0, cost_usd=0.0)
        if chat_id != "manual" and not chat_id.startswith("eval-"):
            telegram.send_message(
                bot_token,
                chat_id,
                f"Sorry, task {task_id} failed or timed out. Check /status or try again.",
            )
        slog.log_event(logger, "notify_failed_sent", task_id=task_id, chat_id=chat_id)
        return {"notified": True, "ok": False}

    tbl = ddb._ddb_resource().Table(ddb.TASKS_TABLE)
    item = tbl.get_item(Key={"task_id": task_id}).get("Item") or {}
    answer = str(item.get("answer") or "(no answer returned)")
    artifacts = item.get("artifacts") or []
    metrics = item.get("metrics") or {}
    prompt = str(item.get("prompt") or event.get("prompt") or "")

    duration_s = float(metrics.get("duration_s", 0) or 0)
    tool_calls = int(metrics.get("tool_calls", 0) or 0)
    cost_usd = _estimate_cost_usd(metrics)

    # Store estimated cost on the task row for Phase 7 /cost aggregation
    from decimal import Decimal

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

    reply = _format_success_message(answer, artifacts)
    if chat_id != "manual" and not chat_id.startswith("eval-"):
        telegram.send_message(bot_token, chat_id, reply)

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
