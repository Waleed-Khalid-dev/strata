"""Proactive human-in-the-loop takeover tool with live screenshot delivery & browser control."""

import json
import time
import urllib.request
import uuid
from typing import Any, Callable, Optional
import boto3

from strands import tool
from agent.tools.budget import TaskBudget, TaskCancelled


def _tg_send_html(
    bot_token: str,
    chat_id: str,
    text: str,
    reply_markup: Optional[dict[str, Any]] = None,
) -> None:
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload: dict[str, Any] = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10):
        pass


def _tg_send_photo_bytes(
    bot_token: str,
    chat_id: str,
    photo_bytes: bytes,
    caption: str = "",
) -> None:
    boundary = f"----StrataHelp{uuid.uuid4().hex}"
    url = f"https://api.telegram.org/bot{bot_token}/sendPhoto"
    parts = [
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"chat_id\"\r\n\r\n{chat_id}\r\n".encode("utf-8"),
    ]
    if caption:
        parts.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"caption\"\r\n\r\n{caption[:1024]}\r\n".encode("utf-8")
        )
    parts.append(
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"photo\"; filename=\"current_page.png\"\r\n"
        f"Content-Type: image/png\r\n\r\n".encode("utf-8")
        + photo_bytes
        + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    req = urllib.request.Request(
        url,
        data=b"".join(parts),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15):
        pass


def process_human_takeover_loop(
    tbl: Any,
    task_id: str,
    browser_session: Any,
    push_frame: Callable[[str], None],
    wait_seconds: int = 300,
    poll_interval: float = 0.9,
) -> tuple[str, str]:
    """Pause the agent, execute live human browser controls, and wait for /reply or Hand Back.

    Returns (outcome, detail) where outcome is 'reply', 'resumed', or 'timeout'.
    Raises TaskCancelled if the user drops/stops the task.
    """
    deadline = time.monotonic() + wait_seconds
    last_processed_seq = 0

    while time.monotonic() < deadline:
        item = tbl.get_item(Key={"task_id": task_id}).get("Item") or {}
        if item.get("cancel_requested"):
            raise TaskCancelled("Task dropped by user.")

        # Execute any newly queued human browser actions (clicks, typing, scrolls, URLs)
        actions = item.get("human_actions") or []
        ran_any = False
        for act in actions:
            seq = int(act.get("seq", 0) or 0)
            if seq <= last_processed_seq:
                continue
            last_processed_seq = seq
            if browser_session is not None:
                try:
                    note = browser_session.execute_human_action(act)
                    push_frame(note)
                    ran_any = True
                except Exception as exc:
                    push_frame(f"Human action error: {exc}")
        if ran_any:
            try:
                tbl.update_item(
                    Key={"task_id": task_id},
                    UpdateExpression="SET human_actions = :empty",
                    ExpressionAttributeValues={":empty": []},
                )
            except Exception:
                pass

        reply = item.get("human_reply")
        if reply:
            tbl.update_item(
                Key={"task_id": task_id},
                UpdateExpression="SET #s = :s, control_mode = :cm REMOVE human_reply, human_question",
                ExpressionAttributeNames={"#s": "status"},
                ExpressionAttributeValues={":s": "RUNNING", ":cm": "AGENT"},
            )
            push_frame("Human replied — resuming agent")
            return "reply", str(reply)

        if item.get("control_mode") == "AGENT":
            tbl.update_item(
                Key={"task_id": task_id},
                UpdateExpression="SET #s = :s REMOVE human_question",
                ExpressionAttributeNames={"#s": "status"},
                ExpressionAttributeValues={":s": "RUNNING"},
            )
            push_frame("Control handed back — resuming agent")
            return "resumed", browser_session.current_url() if browser_session is not None else ""

        time.sleep(poll_interval)

    tbl.update_item(
        Key={"task_id": task_id},
        UpdateExpression="SET #s = :s, control_mode = :cm REMOVE human_question",
        ExpressionAttributeNames={"#s": "status"},
        ExpressionAttributeValues={":s": "RUNNING", ":cm": "AGENT"},
    )
    return "timeout", ""


def make_human_tools(
    task_id: str,
    chat_id: str,
    tasks_table: str,
    bot_token: Optional[str],
    budget: TaskBudget,
    browser_session: Any = None,
    live_url: str = "",
    push_frame: Optional[Callable[[str], None]] = None,
    ddb_table: Any = None,
    region: str = "us-west-2",
    wait_seconds: int = 300,
    poll_interval: float = 0.9,
) -> list[Callable]:
    """Create `request_human_help` tool with automatic screenshot + live browser takeover."""
    tbl = ddb_table or boto3.resource("dynamodb", region_name=region).Table(tasks_table)
    _push = push_frame or (lambda _note: None)

    @tool
    @budget.enforce
    def request_human_help(reason: str) -> str:
        """Pause the task, send the user a live screenshot of the current page, and ask for a decision or browser takeover.

        Use this proactively whenever:
        - There are multiple valid options (e.g., two items at the same price in different colors/sizes).
        - A website requires login, signup, 2FA/OTP, CAPTCHA, or payment approval.
        - You are unsure which option the user prefers.

        Args:
            reason: Clear, concise question explaining the options or what the user needs to do.
        """
        if not bot_token or chat_id == "manual" or chat_id.startswith("eval-"):
            return "HUMAN_UNAVAILABLE: No interactive Telegram session attached."

        # 1. Push fresh live frame and send current page screenshot photo to Telegram
        _push(f"Waiting for human: {reason[:60]}")
        if browser_session is not None and browser_session.has_page:
            png = browser_session.capture_png_bytes()
            if png:
                try:
                    _tg_send_photo_bytes(
                        bot_token,
                        chat_id,
                        png,
                        caption=f"Current page (task {task_id[:8]}): {reason[:900]}",
                    )
                except Exception:
                    pass

        # 2. Mark task WAITING_HUMAN + control_mode=HUMAN so live viewer enables manual clicks
        tbl.update_item(
            Key={"task_id": task_id},
            UpdateExpression="SET #s = :s, control_mode = :cm, human_question = :q REMOVE human_reply",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={
                ":s": "WAITING_HUMAN",
                ":cm": "HUMAN",
                ":q": reason,
            },
        )

        # 3. Send Telegram prompt with clickable Watch/Take Over Live Browser button
        markup = None
        if live_url:
            markup = {
                "inline_keyboard": [
                    [{"text": "Watch & Take Over Live Browser", "url": live_url}],
                ]
            }
        try:
            _tg_send_html(
                bot_token,
                chat_id,
                (
                    f"<b>Need your decision / takeover</b> (task <code>{task_id[:8]}</code>)\n\n"
                    f"{reason}\n\n"
                    f"Reply with <code>/reply &lt;your choice&gt;</code>, open the live browser to take over directly, "
                    f"or send <code>/stop</code> to drop this task."
                ),
                reply_markup=markup,
            )
        except Exception as exc:
            return f"Failed to reach human in Telegram: {exc}"

        outcome, detail = process_human_takeover_loop(
            tbl=tbl,
            task_id=task_id,
            browser_session=browser_session,
            push_frame=_push,
            wait_seconds=wait_seconds,
            poll_interval=poll_interval,
        )
        if outcome == "reply":
            cur = browser_session.current_url() if browser_session is not None else ""
            return f"HUMAN_REPLY: {detail}\nCurrent browser URL: {cur}. Continue the task using page_text if needed."
        if outcome == "resumed":
            return (
                f"HUMAN_HANDED_BACK: The human finished operating the live browser directly "
                f"(current URL: {detail}). Call page_text() to inspect the updated page and continue the task."
            )
        return "HUMAN_TIMEOUT: No reply received within 5 minutes; summarize current progress and stop."

    return [request_human_help]
