"""EventBridge Scheduler commands (/schedule, /schedules, /unschedule) in Asia/Karachi."""

import json
import os
import re
import uuid
from typing import Any
import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from common import config, ddb

TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
SCHEDULES_TABLE = os.environ.get("SCHEDULES_TABLE", "strata-schedules")

_scheduler = None


def _get_scheduler():
    global _scheduler
    if _scheduler is None:
        _scheduler = boto3.client("scheduler", region_name=config.REGION)
    return _scheduler


def handle_schedule(chat_id: str | int, args_text: str, table=None) -> str:
    """Create a daily EventBridge Scheduler cron job in Asia/Karachi."""
    parts = args_text.strip().split(None, 1)
    if len(parts) < 2 or not TIME_RE.match(parts[0]):
        return "Usage: /schedule HH:MM <prompt>  (24h Asia/Karachi time, e.g. /schedule 08:00 Check price)"

    hh, mm = parts[0].split(":")
    prompt = parts[1].strip()
    schedule_id = uuid.uuid4().hex[:8]
    aws_name = f"strata-sched-{schedule_id}"
    cron_expr = f"cron({int(mm)} {int(hh)} * * ? *)"

    queue_arn = os.environ["TASKS_QUEUE_ARN"]
    role_arn = os.environ["SCHEDULER_ROLE_ARN"]

    _get_scheduler().create_schedule(
        Name=aws_name,
        ScheduleExpression=cron_expr,
        ScheduleExpressionTimezone="Asia/Karachi",
        FlexibleTimeWindow={"Mode": "OFF"},
        Target={
            "Arn": queue_arn,
            "RoleArn": role_arn,
            "Input": json.dumps(
                {
                    "chat_id": str(chat_id),
                    "text": prompt,
                    "scheduled": True,
                    "schedule_id": schedule_id,
                }
            ),
        },
    )

    tbl = table or ddb._ddb_resource().Table(SCHEDULES_TABLE)
    tbl.put_item(
        Item={
            "chat_id": str(chat_id),
            "schedule_id": schedule_id,
            "aws_name": aws_name,
            "time_pkt": parts[0],
            "prompt": prompt,
            "created_at": ddb.utc_now_iso(),
        }
    )
    return f"Scheduled daily at {parts[0]} Asia/Karachi.\nID: {schedule_id}\nPrompt: {prompt}"


def handle_list_schedules(chat_id: str | int, table=None) -> str:
    """List active schedules for a chat."""
    tbl = table or ddb._ddb_resource().Table(SCHEDULES_TABLE)
    resp = tbl.query(KeyConditionExpression=Key("chat_id").eq(str(chat_id)))
    items = resp.get("Items", [])
    if not items:
        return "No active schedules."
    lines = ["Active schedules (Asia/Karachi):"]
    for item in items:
        lines.append(f"- {item['schedule_id']} | {item['time_pkt']} | {item['prompt'][:80]}")
    return "\n".join(lines)


def handle_unschedule(chat_id: str | int, schedule_id: str, table=None) -> str:
    """Delete an EventBridge schedule and its DynamoDB record."""
    sid = schedule_id.strip()
    if not sid:
        return "Usage: /unschedule <schedule_id>"

    tbl = table or ddb._ddb_resource().Table(SCHEDULES_TABLE)
    item = tbl.get_item(Key={"chat_id": str(chat_id), "schedule_id": sid}).get("Item")
    if not item:
        return f"Schedule not found: {sid}"

    try:
        _get_scheduler().delete_schedule(Name=item["aws_name"])
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ResourceNotFoundException":
            raise

    tbl.delete_item(Key={"chat_id": str(chat_id), "schedule_id": sid})
    return f"Removed schedule {sid}."
