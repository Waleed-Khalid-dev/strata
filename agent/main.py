"""Ephemeral Fargate task entrypoint for the Strata Strands agent (with live browser streaming & takeover)."""

from decimal import Decimal
import json
import os
from pathlib import Path
import shutil
import time
from typing import Any, Optional
import urllib.request
import boto3

from strands import Agent
from strands.models.gemini import GeminiModel

from agent.prompts import SYSTEM_PROMPT
from agent.tools.artifacts import make_artifact_tools
from agent.tools.browser_tools import BrowserSession, make_browser_tools
from agent.tools.budget import TaskBudget, TaskCancelled
from agent.tools.code_tools import make_code_tools
from agent.tools.human import make_human_tools, process_human_takeover_loop
from agent.tools.kv import make_kv_tools

DEFAULT_REGION = "us-west-2"
DEFAULT_MODEL = "gemini-3.5-flash-lite"


def _load_secret_json(secret_name: str, region: str) -> dict[str, Any]:
    sm = boto3.client("secretsmanager", region_name=region)
    return json.loads(sm.get_secret_value(SecretId=secret_name)["SecretString"])


def _load_api_key(secret_name: str, region: str) -> str:
    return _load_secret_json(secret_name, region)["api_key"]


class _LiveProgress:
    """Throttled best-effort live status editor for a Telegram message (keeps Watch Live button)."""

    def __init__(
        self,
        bot_token: Optional[str],
        chat_id: str,
        message_id: Optional[int],
        task_id: str,
        live_url: str = "",
    ) -> None:
        self._bot_token = bot_token
        self._chat_id = chat_id
        self._message_id = message_id
        self._task_id = task_id
        self._live_url = live_url
        self._last_sent = 0.0

    def update(self, text: str, force: bool = False) -> None:
        if not self._bot_token or not self._message_id:
            return
        now = time.monotonic()
        if not force and (now - self._last_sent) < 2.2:
            return
        self._last_sent = now
        url = f"https://api.telegram.org/bot{self._bot_token}/editMessageText"
        payload: dict[str, Any] = {
            "chat_id": self._chat_id,
            "message_id": int(self._message_id),
            "text": text,
            "parse_mode": "HTML",
        }
        if self._live_url:
            payload["reply_markup"] = {
                "inline_keyboard": [[{"text": "Watch Live Browser", "url": self._live_url}]]
            }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=4):
                pass
        except Exception:
            pass

    def on_tool(self, step: int, tool_name: str) -> None:
        labels = {
            "open_url": "Opening web page",
            "page_text": "Reading page contents",
            "extract_table": "Extracting structured data",
            "fill": "Filling form input",
            "click": "Clicking element",
            "press": "Pressing key",
            "wait_for": "Waiting for page element",
            "screenshot": "Capturing proof screenshot",
            "write_file": "Writing project files",
            "run_python": "Running Python script",
            "publish_site": "Publishing HTTPS website",
            "save_artifact": "Uploading artifact to S3",
            "kv_get": "Reading KV memory",
            "kv_set": "Saving KV memory",
            "request_human_help": "Asking you for a decision / takeover",
        }
        desc = labels.get(tool_name, tool_name)
        self.update(
            f"<b>Strata</b> running <code>{self._task_id[:8]}</code>\n"
            f"Step {step}/35: {desc}..."
        )


class _LiveStreamer:
    """Streams viewport JPEG frames to S3 live/{task_id}/frame.jpg and live state to DynamoDB."""

    def __init__(
        self,
        s3_client: Any,
        ddb_table: Any,
        bucket: str,
        task_id: str,
        browser_session: BrowserSession,
    ) -> None:
        self._s3 = s3_client
        self._tbl = ddb_table
        self._bucket = bucket
        self._task_id = task_id
        self._browser = browser_session
        self._log: list[str] = []

    def push_frame(self, note: str) -> None:
        ts = time.strftime("%H:%M:%S", time.gmtime())
        self._log.append(f"[{ts}] {note}")
        self._log = self._log[-20:]
        has_frame = False
        if self._browser.has_page:
            jpg = self._browser.capture_jpeg_bytes(quality=65)
            if jpg:
                try:
                    self._s3.put_object(
                        Bucket=self._bucket,
                        Key=f"live/{self._task_id}/frame.jpg",
                        Body=jpg,
                        ContentType="image/jpeg",
                        CacheControl="no-store",
                    )
                    has_frame = True
                except Exception:
                    pass
        try:
            self._tbl.update_item(
                Key={"task_id": self._task_id},
                UpdateExpression=(
                    "SET live_step = :st, live_url = :lu, live_log = :lg, "
                    "live_frame_ts = :ts, live_has_frame = :hf"
                ),
                ExpressionAttributeValues={
                    ":st": note[:200],
                    ":lu": self._browser.current_url()[:500],
                    ":lg": self._log,
                    ":ts": int(time.time() * 1000),
                    ":hf": has_frame,
                },
            )
        except Exception:
            pass


def _run_with_backoff(agent: Agent, prompt: str, max_attempts: int = 4) -> Any:
    """Invoke Strands agent with exponential backoff on HTTP 429 rate-limit errors."""
    delay = 5.0
    for attempt in range(1, max_attempts + 1):
        try:
            return agent(prompt)
        except TaskCancelled:
            raise
        except Exception as exc:
            msg = str(exc).lower()
            is_rate_limit = "429" in msg or "resource_exhausted" in msg or "rate limit" in msg
            if not is_rate_limit or attempt == max_attempts:
                raise
            time.sleep(delay)
            delay *= 2


def _extract_token_usage(result: Any) -> dict[str, int]:
    usage = getattr(getattr(result, "metrics", None), "accumulated_usage", None) or {}
    return {
        "input_tokens": int(usage.get("inputTokens", 0) or 0),
        "output_tokens": int(usage.get("outputTokens", 0) or 0),
        "total_tokens": int(usage.get("totalTokens", 0) or 0),
    }


def _to_ddb_value(val: Any) -> Any:
    if isinstance(val, float):
        return Decimal(str(round(val, 4)))
    if isinstance(val, dict):
        return {k: _to_ddb_value(v) for k, v in val.items()}
    if isinstance(val, list):
        return [_to_ddb_value(v) for v in val]
    return val


def _write_task_result(
    region: str,
    table_name: str,
    task_id: str,
    answer: str,
    artifacts: list[dict[str, str]],
    metrics: dict[str, Any],
    status: str = "AGENT_DONE",
) -> None:
    ddb = boto3.resource("dynamodb", region_name=region)
    tbl = ddb.Table(table_name)
    tbl.update_item(
        Key={"task_id": task_id},
        UpdateExpression=(
            "SET #s = :s, answer = :a, artifacts = :art, #m = :m, control_mode = :cm, updated_at = :u"
        ),
        ExpressionAttributeNames={"#s": "status", "#m": "metrics"},
        ExpressionAttributeValues={
            ":s": status,
            ":a": answer,
            ":art": _to_ddb_value(artifacts),
            ":m": _to_ddb_value(metrics),
            ":cm": "AGENT",
            ":u": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        },
    )


def run_task() -> dict[str, Any]:
    region = os.environ.get("AWS_REGION", DEFAULT_REGION)
    task_id = os.environ["TASK_ID"]
    chat_id = os.environ.get("CHAT_ID", "manual")
    prompt = os.environ["PROMPT"]
    bucket = os.environ["ARTIFACT_BUCKET"]
    site_base_url = os.environ["SITE_BASE_URL"]
    tasks_table = os.environ.get("TASKS_TABLE", "strata-tasks")
    kv_table = os.environ.get("KV_TABLE", "")
    secret_name = os.environ.get("LLM_SECRET_NAME", "strata/llm")
    model_id = os.environ.get("LLM_MODEL", DEFAULT_MODEL)
    history_json = os.environ.get("HISTORY_JSON", "")

    api_origin = site_base_url.rsplit("/sites", 1)[0]
    live_url = f"{api_origin}/live/{task_id}"

    workdir = Path(f"/tmp/strata-work/{task_id}")
    s3_client = boto3.client("s3", region_name=region)
    ddb_tbl = boto3.resource("dynamodb", region_name=region).Table(tasks_table)

    bot_token: Optional[str] = None
    status_msg_id: Optional[int] = None
    is_interactive = chat_id != "manual" and not chat_id.startswith("eval-")
    if is_interactive:
        try:
            bot_token = _load_secret_json(
                os.environ.get("TELEGRAM_SECRET_NAME", "strata/telegram"), region
            ).get("bot_token")
            row = ddb_tbl.get_item(Key={"task_id": task_id}).get("Item") or {}
            if row.get("status_message_id") is not None:
                status_msg_id = int(row["status_message_id"])
        except Exception:
            pass

    browser_session = BrowserSession()
    streamer = _LiveStreamer(s3_client, ddb_tbl, bucket, task_id, browser_session)
    progress = _LiveProgress(bot_token, chat_id, status_msg_id, task_id, live_url=live_url)
    progress.update(
        f"<b>Strata</b> sandbox ready (<code>{task_id[:8]}</code>)\nPlanning steps with Gemini 3.5 Flash-Lite...",
        force=True,
    )
    streamer.push_frame("Sandbox ready — initializing Strata agent")

    def _before_tool(tool_name: str) -> None:
        if not is_interactive:
            return
        try:
            item = ddb_tbl.get_item(Key={"task_id": task_id}).get("Item") or {}
        except Exception:
            return
        if item.get("cancel_requested"):
            raise TaskCancelled("Task dropped by user.")
        if item.get("control_mode") == "HUMAN":
            progress.update(
                f"<b>Strata</b> paused (<code>{task_id[:8]}</code>)\nYou have control of the live browser. Click 'Hand Back' when ready.",
                force=True,
            )
            streamer.push_frame("Paused — human took over browser")
            process_human_takeover_loop(
                tbl=ddb_tbl,
                task_id=task_id,
                browser_session=browser_session,
                push_frame=streamer.push_frame,
                wait_seconds=300,
            )

    budget = TaskBudget(
        max_calls=35,
        max_seconds=540.0,
        on_tool_call=progress.on_tool,
        before_tool_call=_before_tool,
    )
    artifacts: list[dict[str, str]] = []
    t0 = time.monotonic()

    try:
        api_key = _load_api_key(secret_name, region)
        model = GeminiModel(
            client_args={"api_key": api_key},
            model_id=model_id,
            params={"temperature": 0.0, "max_output_tokens": 16384},
        )
        tools = [
            *make_code_tools(workdir=workdir, budget=budget),
            *make_artifact_tools(
                workdir=workdir,
                task_id=task_id,
                bucket=bucket,
                site_base_url=site_base_url,
                budget=budget,
                artifacts_out=artifacts,
                s3_client=s3_client,
                region=region,
            ),
            *make_browser_tools(
                session=browser_session,
                workdir=workdir,
                task_id=task_id,
                bucket=bucket,
                budget=budget,
                artifacts_out=artifacts,
                s3_client=s3_client,
                region=region,
                on_frame=streamer.push_frame,
            ),
            *make_human_tools(
                task_id=task_id,
                chat_id=chat_id,
                tasks_table=tasks_table,
                bot_token=bot_token,
                budget=budget,
                browser_session=browser_session,
                live_url=live_url,
                push_frame=streamer.push_frame,
                ddb_table=ddb_tbl,
                region=region,
            ),
        ]
        if kv_table:
            tools.extend(
                make_kv_tools(
                    chat_id=chat_id,
                    table_name=kv_table,
                    budget=budget,
                    region=region,
                )
            )

        agent = Agent(model=model, system_prompt=SYSTEM_PROMPT, tools=tools)

        full_prompt = prompt
        if history_json and history_json != "[]":
            full_prompt = f"Recent conversation context (JSON):\n{history_json}\n\nCurrent task:\n{prompt}"

        try:
            result = _run_with_backoff(agent, full_prompt)
            answer = str(result).strip()
            usage = _extract_token_usage(result)
        except TaskCancelled:
            answer = f"Task `{task_id[:8]}` was dropped/stopped by your request."
            usage = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
            streamer.push_frame("Task dropped by user")

        metrics = {
            "duration_s": round(time.monotonic() - t0, 2),
            "tool_calls": budget.calls,
            "model": model_id,
            **usage,
        }
        _write_task_result(
            region=region,
            table_name=tasks_table,
            task_id=task_id,
            answer=answer,
            artifacts=artifacts,
            metrics=metrics,
        )
        summary = {"task_id": task_id, "status": "AGENT_DONE", "artifacts": artifacts, "metrics": metrics}
        print(json.dumps(summary))
        return summary
    finally:
        browser_session.close()
        shutil.rmtree(workdir, ignore_errors=True)


if __name__ == "__main__":
    run_task()
