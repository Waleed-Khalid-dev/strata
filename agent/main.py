"""Ephemeral Fargate task entrypoint for the Strata Strands agent."""

from decimal import Decimal
import json
import os
from pathlib import Path
import shutil
import time
from typing import Any
import boto3

from strands import Agent
from strands.models.gemini import GeminiModel

from agent.prompts import SYSTEM_PROMPT
from agent.tools.artifacts import make_artifact_tools
from agent.tools.browser_tools import BrowserSession, make_browser_tools
from agent.tools.budget import TaskBudget
from agent.tools.code_tools import make_code_tools
from agent.tools.kv import make_kv_tools

DEFAULT_REGION = "us-west-2"
DEFAULT_MODEL = "gemini-3.5-flash-lite"


def _load_api_key(secret_name: str, region: str) -> str:
    sm = boto3.client("secretsmanager", region_name=region)
    data = json.loads(sm.get_secret_value(SecretId=secret_name)["SecretString"])
    return data["api_key"]


def _run_with_backoff(agent: Agent, prompt: str, max_attempts: int = 4) -> Any:
    """Invoke Strands agent with exponential backoff on HTTP 429 rate-limit errors."""
    delay = 5.0
    for attempt in range(1, max_attempts + 1):
        try:
            return agent(prompt)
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
            "SET #s = :s, answer = :a, artifacts = :art, #m = :m, updated_at = :u"
        ),
        ExpressionAttributeNames={"#s": "status", "#m": "metrics"},
        ExpressionAttributeValues={
            ":s": status,
            ":a": answer,
            ":art": _to_ddb_value(artifacts),
            ":m": _to_ddb_value(metrics),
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

    workdir = Path(f"/tmp/strata-work/{task_id}")
    budget = TaskBudget(max_calls=25, max_seconds=480.0)
    artifacts: list[dict[str, str]] = []
    browser_session = BrowserSession()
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
                region=region,
            ),
            *make_browser_tools(
                session=browser_session,
                workdir=workdir,
                task_id=task_id,
                bucket=bucket,
                budget=budget,
                artifacts_out=artifacts,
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

        result = _run_with_backoff(agent, full_prompt)
        answer = str(result).strip()
        usage = _extract_token_usage(result)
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
