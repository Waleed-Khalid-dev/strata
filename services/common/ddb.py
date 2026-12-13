"""DynamoDB helpers for deduplication, task tracking, and conversation history."""

import os
import time
from datetime import datetime, timezone
from typing import Any, Optional
import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

REGION = os.environ.get("AWS_REGION", "us-west-2")
UPDATES_TABLE = os.environ.get("UPDATES_TABLE", "strata-updates")
TASKS_TABLE = os.environ.get("TASKS_TABLE", "strata-tasks")
CONVERSATIONS_TABLE = os.environ.get("CONVERSATIONS_TABLE", "strata-conversations")


def _ddb_resource():
    return boto3.resource("dynamodb", region_name=REGION)


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def claim_update_id(update_id: int | str, ttl_seconds: int = 86400, table=None) -> bool:
    """Atomically claim a Telegram update_id. Returns False if already seen."""
    tbl = table or _ddb_resource().Table(UPDATES_TABLE)
    expires_at = int(time.time()) + ttl_seconds
    try:
        tbl.put_item(
            Item={"update_id": str(update_id), "ttl": expires_at},
            ConditionExpression="attribute_not_exists(update_id)",
        )
        return True
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise


def create_task(
    task_id: str,
    chat_id: str | int,
    prompt: str,
    status_message_id: Optional[int] = None,
    table=None,
) -> dict[str, Any]:
    """Insert a QUEUED task row into strata-tasks."""
    tbl = table or _ddb_resource().Table(TASKS_TABLE)
    item: dict[str, Any] = {
        "task_id": task_id,
        "chat_id": str(chat_id),
        "created_at": utc_now_iso(),
        "status": "QUEUED",
        "prompt": prompt,
    }
    if status_message_id is not None:
        item["status_message_id"] = int(status_message_id)
    tbl.put_item(Item=item)
    return item


def save_human_reply(chat_id: str | int, reply_text: str, table=None) -> Optional[str]:
    """Store a human-in-the-loop reply on the latest RUNNING/WAITING_HUMAN task for `chat_id`."""
    latest = get_latest_task_for_chat(chat_id, table=table)
    if not latest or latest.get("status") not in {"RUNNING", "WAITING_HUMAN", "QUEUED"}:
        return None
    tbl = table or _ddb_resource().Table(TASKS_TABLE)
    tbl.update_item(
        Key={"task_id": latest["task_id"]},
        UpdateExpression="SET human_reply = :r, updated_at = :u",
        ExpressionAttributeValues={":r": reply_text, ":u": utc_now_iso()},
    )
    return str(latest["task_id"])


def request_cancel_task(chat_id: str | int, table=None) -> Optional[str]:
    """Mark the latest active task for `chat_id` as cancel_requested so Fargate stops cleanly."""
    latest = get_latest_task_for_chat(chat_id, table=table)
    if not latest or latest.get("status") not in {"RUNNING", "WAITING_HUMAN", "QUEUED"}:
        return None
    tbl = table or _ddb_resource().Table(TASKS_TABLE)
    tbl.update_item(
        Key={"task_id": latest["task_id"]},
        UpdateExpression="SET cancel_requested = :c, updated_at = :u",
        ExpressionAttributeValues={":c": True, ":u": utc_now_iso()},
    )
    return str(latest["task_id"])


def get_latest_task_for_chat(chat_id: str | int, table=None) -> Optional[dict[str, Any]]:
    """Fetch the most recent task for a chat via chat-created-index GSI."""
    tbl = table or _ddb_resource().Table(TASKS_TABLE)
    resp = tbl.query(
        IndexName="chat-created-index",
        KeyConditionExpression=Key("chat_id").eq(str(chat_id)),
        ScanIndexForward=False,
        Limit=1,
    )
    items = resp.get("Items", [])
    return items[0] if items else None


def get_recent_turns(chat_id: str | int, limit: int = 10, table=None) -> list[dict[str, str]]:
    """Return up to `limit` most recent conversation turns in chronological order."""
    tbl = table or _ddb_resource().Table(CONVERSATIONS_TABLE)
    resp = tbl.query(
        KeyConditionExpression=Key("chat_id").eq(str(chat_id)),
        ScanIndexForward=False,
        Limit=limit,
    )
    items = list(reversed(resp.get("Items", [])))
    return [{"role": item["role"], "text": item["text"]} for item in items]


def append_turn(
    chat_id: str | int,
    role: str,
    text: str,
    ttl_days: int = 30,
    table=None,
) -> None:
    """Append a user or assistant turn to strata-conversations."""
    tbl = table or _ddb_resource().Table(CONVERSATIONS_TABLE)
    now_ns = time.time_ns()
    tbl.put_item(
        Item={
            "chat_id": str(chat_id),
            "ts": f"{now_ns:020d}",
            "role": role,
            "text": text,
            "ttl": int(time.time()) + ttl_days * 86400,
        }
    )


def increment_daily_count(chat_id: str | int, max_daily: int = 30, table=None) -> tuple[bool, int]:
    """Atomically increment per-chat daily task counter. Returns (allowed, count)."""
    tbl = table or _ddb_resource().Table(UPDATES_TABLE)
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    key = f"daily#{chat_id}#{day}"
    expires_at = int(time.time()) + 48 * 3600
    resp = tbl.update_item(
        Key={"update_id": key},
        UpdateExpression="ADD #c :one SET #t = if_not_exists(#t, :ttl)",
        ExpressionAttributeNames={"#c": "count", "#t": "ttl"},
        ExpressionAttributeValues={":one": 1, ":ttl": expires_at},
        ReturnValues="UPDATED_NEW",
    )
    count = int(resp["Attributes"]["count"])
    return count <= max_daily, count


def get_today_spend_summary(chat_id: str | int, table=None) -> tuple[int, float]:
    """Return (task_count, estimated_cost_usd) for today (UTC) for a chat."""
    tbl = table or _ddb_resource().Table(TASKS_TABLE)
    today_prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    resp = tbl.query(
        IndexName="chat-created-index",
        KeyConditionExpression=Key("chat_id").eq(str(chat_id))
        & Key("created_at").begins_with(today_prefix),
    )
    items = resp.get("Items", [])
    total_usd = sum(float(i.get("estimated_cost_usd", 0) or 0) for i in items)
    return len(items), round(total_usd, 6)
