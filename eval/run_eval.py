"""Phase 5 & Phase 9 evaluation harness: run S1-S4 through Step Functions and export CSVs."""

import argparse
import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import time
import uuid
import boto3
import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS_PATH = ROOT / "eval" / "scenarios.yaml"
RESULTS_DIR = ROOT / "eval" / "results"


def _stack_output(cfn, stack_name: str, key: str) -> str:
    resp = cfn.describe_stacks(StackName=stack_name)
    for out in resp["Stacks"][0].get("Outputs", []):
        if out["OutputKey"] == key:
            return out["OutputValue"]
    raise RuntimeError(f"Output {key} not found on {stack_name}")


def _evaluate_checks(scenario: dict, item: dict) -> tuple[bool, str]:
    status = item.get("status", "")
    if status != "DONE":
        return False, f"status={status}"

    answer = str(item.get("answer") or "")
    answer_low = answer.lower()
    checks = scenario.get("checks") or {}

    for needle in checks.get("must_contain_all", []):
        if needle.lower() not in answer_low:
            return False, f"missing:{needle}"

    if checks.get("verify_artifact_http"):
        artifacts = item.get("artifacts") or []
        if not artifacts:
            return False, "no_artifacts"
        url = str(artifacts[0].get("url", ""))
        ext = checks.get("artifact_ext")
        if ext and not str(artifacts[0].get("name", "")).lower().endswith(ext):
            return False, f"wrong_ext:{artifacts[0].get('name')}"
        try:
            r = requests.get(url, timeout=15)
            if r.status_code != 200:
                return False, f"artifact_http_{r.status_code}"
            needle = checks.get("artifact_must_contain")
            if needle and needle.lower() not in r.text.lower():
                return False, f"artifact_missing:{needle}"
        except Exception as exc:
            return False, f"artifact_fetch_err:{exc}"

    return True, "ok"


def run_single(
    sfn,
    ddb_table,
    sm_arn: str,
    scenario: dict,
    chat_id: str,
    timeout_s: int = 420,
) -> dict:
    task_id = f"eval-{scenario['id'].lower()}-{uuid.uuid4().hex[:8]}"
    created_at = datetime.now(timezone.utc).isoformat()
    ddb_table.put_item(
        Item={
            "task_id": task_id,
            "chat_id": chat_id,
            "created_at": created_at,
            "status": "QUEUED",
            "prompt": scenario["prompt"],
        }
    )

    t0 = time.monotonic()
    exec_resp = sfn.start_execution(
        stateMachineArn=sm_arn,
        name=task_id,
        input=json.dumps(
            {
                "task_id": task_id,
                "chat_id": chat_id,
                "prompt": scenario["prompt"],
                "history_json": "[]",
                "scheduled": False,
            }
        ),
    )
    exec_arn = exec_resp["executionArn"]

    final_exec_status = "TIMEOUT"
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        desc = sfn.describe_execution(executionArn=exec_arn)
        st = desc["status"]
        if st in {"SUCCEEDED", "FAILED", "TIMED_OUT", "ABORTED"}:
            final_exec_status = st
            break
        time.sleep(5)

    e2e_s = round(time.monotonic() - t0, 2)
    item = ddb_table.get_item(Key={"task_id": task_id}).get("Item") or {}
    passed, note = _evaluate_checks(scenario, item)
    metrics = item.get("metrics") or {}

    return {
        "scenario": scenario["id"],
        "task_id": task_id,
        "sfn_status": final_exec_status,
        "ddb_status": item.get("status", ""),
        "success": passed,
        "note": note,
        "e2e_s": e2e_s,
        "agent_duration_s": float(metrics.get("duration_s", 0) or 0),
        "tool_calls": int(metrics.get("tool_calls", 0) or 0),
        "input_tokens": int(metrics.get("input_tokens", 0) or 0),
        "output_tokens": int(metrics.get("output_tokens", 0) or 0),
        "total_tokens": int(metrics.get("total_tokens", 0) or 0),
        "estimated_cost_usd": float(item.get("estimated_cost_usd", 0) or 0),
        "artifacts": len(item.get("artifacts") or []),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Strata evaluation suite via Step Functions.")
    parser.add_argument("--scenarios", nargs="+", default=["S1", "S2", "S3", "S4"])
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--delay-sec", type=int, default=8)
    parser.add_argument("--chat-id", default="eval-harness")
    args = parser.parse_args()

    profile = os.environ.get("AWS_PROFILE", "strata")
    region = os.environ.get("AWS_REGION", "us-west-2")
    session = boto3.Session(profile_name=profile, region_name=region)

    cfn = session.client("cloudformation")
    sfn = session.client("stepfunctions")
    ecs = session.client("ecs")
    ddb_table = session.resource("dynamodb").Table("strata-tasks")

    sm_arn = _stack_output(cfn, "StrataWorkflowStack", "StateMachineArn")
    cluster = _stack_output(cfn, "StrataComputeStack", "ClusterName")

    all_scenarios = yaml.safe_load(SCENARIOS_PATH.read_text(encoding="utf-8"))["scenarios"]
    selected = [s for s in all_scenarios if s["id"] in set(args.scenarios)]
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    date_tag = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    for sc in selected:
        rows = []
        for idx in range(1, args.runs + 1):
            print(f"[{sc['id']}] run {idx}/{args.runs}...", flush=True)
            row = run_single(sfn, ddb_table, sm_arn, sc, chat_id=args.chat_id)
            rows.append(row)
            print(
                f"  -> task={row['task_id']} success={row['success']} ({row['note']}) "
                f"e2e={row['e2e_s']}s agent={row['agent_duration_s']}s tools={row['tool_calls']} "
                f"tokens={row['total_tokens']} cost=${row['estimated_cost_usd']:.6f}",
                flush=True,
            )
            if idx < args.runs or sc != selected[-1]:
                time.sleep(args.delay_sec)

        out_csv = RESULTS_DIR / f"{date_tag}_{sc['id']}.csv"
        write_header = not out_csv.exists()
        with out_csv.open("a", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            if write_header:
                writer.writeheader()
            writer.writerows(rows)
        ok_count = sum(1 for r in rows if r["success"])
        print(f"[{sc['id']}] summary: {ok_count}/{len(rows)} passed -> {out_csv}", flush=True)

    running = ecs.list_tasks(cluster=cluster, desiredStatus="RUNNING")["taskArns"]
    print(f"Remaining RUNNING tasks in {cluster}: {len(running)}")


if __name__ == "__main__":
    main()
