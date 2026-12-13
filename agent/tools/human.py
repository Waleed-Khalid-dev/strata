"""Human-in-the-loop takeover tool: pauses agent, sends Telegram prompt, waits for /reply."""

import json
import time
import urllib.request
from typing import Any, Callable, Optional
import boto3

from strands import tool
from agent.tools.budget import TaskBudget


def _tg_send(bot_token: str, chat_id: str, text: str) -> None:
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    body = json.dumps({"chat_id": chat_id, "text": text, "parse_mode": "HTML"}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=8):
        pass


def make_human_tools(
    task_id: str,
    chat_id: str,
    tasks_table: str,
    bot_token: Optional[str],
    budget: TaskBudget,
    ddb_table: Any = None,
    region: str = "us-west-2",
    wait_seconds: int = 120,
    poll_interval: float = 3.0,
) -> list[Callable]:
    """Create `request_human_help` tool allowing live human intervention via Telegram `/reply`."""
    tbl = ddb_table or boto3.resource("dynamodb", region_name=region).Table(tasks_table)

    @tool
    @budget.enforce
    def request_human_help(reason: str) -> str:
        """Pause and ask the human user in Telegram for missing input (e.g. OTP, confirmation, decision).

        Args:
            reason: Clear explanation of what input or decision is needed from the human.
        """
        if not bot_token or chat_id == "manual" or chat_id.startswith("eval-"):
            return "HUMAN_UNAVAILABLE: No interactive Telegram session attached."

        tbl.update_item(
            Key={"task_id": task_id},
            UpdateExpression="SET #s = :s REMOVE human_reply",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":s": "WAITING_HUMAN"},
        )
        try:
            _tg_send(
                bot_token,
                chat_id,
                (
                    f"<b>Human input needed</b> (task <code>{task_id[:8]}</code>)\n"
                    f"{reason}\n\n"
                    f"Reply with: <code>/reply &lt;your answer&gt;</code> (waiting {wait_seconds}s)"
                ),
            )
        except Exception as exc:
            return f"Failed to reach human in Telegram: {exc}"

        deadline = time.monotonic() + wait_seconds
        while time.monotonic() < deadline:
            item = tbl.get_item(Key={"task_id": task_id}).get("Item") or {}
            reply = item.get("human_reply")
            if reply:
                tbl.update_item(
                    Key={"task_id": task_id},
                    UpdateExpression="SET #s = :s REMOVE human_reply",
                    ExpressionAttributeNames={"#s": "status"},
                    ExpressionAttributeValues={":s": "RUNNING"},
                )
                return f"HUMAN_REPLY: {reply}"
            time.sleep(poll_interval)

        tbl.update_item(
            Key={"task_id": task_id},
            UpdateExpression="SET #s = :s",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":s": "RUNNING"},
        )
        return "HUMAN_TIMEOUT: No reply received in time; report what is pending and stop."

    return [request_human_help]
