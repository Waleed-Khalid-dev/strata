"""SQS consumer that starts idempotent Step Functions executions (name = task_id)."""

import json
import os
import uuid
from typing import Any
import boto3
from botocore.exceptions import ClientError

from common import config, ddb, logging as slog

logger = slog.get_logger("strata.starter")
_sfn = None


def _get_sfn():
    global _sfn
    if _sfn is None:
        _sfn = boto3.client("stepfunctions", region_name=config.REGION)
    return _sfn


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Start one Standard Step Functions execution per SQS task message."""
    state_machine_arn = os.environ["STATE_MACHINE_ARN"]
    started = 0
    duplicates = 0

    for record in event.get("Records", []):
        payload = json.loads(record["body"])
        chat_id = str(payload["chat_id"])
        text = payload["text"]
        task_id = payload.get("task_id")
        if not task_id:
            # Scheduled EventBridge events arrive without a pre-created task row
            task_id = f"sched-{uuid.uuid4().hex[:12]}"
            ddb.create_task(task_id=task_id, chat_id=chat_id, prompt=text)

        history = ddb.get_recent_turns(chat_id, limit=6)
        sfn_input = {
            "task_id": task_id,
            "chat_id": chat_id,
            "prompt": text,
            "history_json": json.dumps(history),
            "scheduled": bool(payload.get("scheduled", False)),
        }

        try:
            _get_sfn().start_execution(
                stateMachineArn=state_machine_arn,
                name=task_id,
                input=json.dumps(sfn_input),
            )
            started += 1
            slog.log_event(logger, "sfn_started", task_id=task_id, chat_id=chat_id)
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ExecutionAlreadyExists":
                duplicates += 1
                slog.log_event(logger, "sfn_duplicate_ignored", task_id=task_id)
            else:
                raise

    return {"started": started, "duplicates": duplicates}
