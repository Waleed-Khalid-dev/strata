"""Unit tests for Phase 4 starter and notify Lambdas."""

import json
import os
import sys
from pathlib import Path
from unittest.mock import MagicMock

from botocore.exceptions import ClientError

SERVICES_DIR = Path(__file__).resolve().parents[1] / "services"
if str(SERVICES_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICES_DIR))

os.environ.setdefault("STATE_MACHINE_ARN", "arn:aws:states:us-west-2:000000000000:stateMachine:strata-task-workflow")
os.environ.setdefault("AWS_REGION", "us-west-2")

from common import config, ddb, telegram  # noqa: E402
from notify import handler as notify_handler  # noqa: E402
from starter import handler as starter_handler  # noqa: E402


def test_starter_handles_duplicate_execution_idempotently(monkeypatch):
    monkeypatch.setattr(ddb, "get_recent_turns", lambda cid, limit=6: [])
    sfn_mock = MagicMock()
    sfn_mock.start_execution.side_effect = [
        {"executionArn": "arn:1"},
        ClientError({"Error": {"Code": "ExecutionAlreadyExists", "Message": "dup"}}, "StartExecution"),
    ]
    monkeypatch.setattr(starter_handler, "_get_sfn", lambda: sfn_mock)

    record = {"body": json.dumps({"task_id": "t-dup", "chat_id": "111", "text": "hi"})}
    res = starter_handler.lambda_handler({"Records": [record, record]}, None)
    assert res == {"started": 1, "duplicates": 1}


def test_notify_success_formats_artifacts_and_sends(monkeypatch):
    monkeypatch.setattr(config, "get_telegram_secret", lambda: {"bot_token": "tok"})
    tbl_mock = MagicMock()
    tbl_mock.get_item.return_value = {
        "Item": {
            "task_id": "t-1",
            "answer": "Done!",
            "artifacts": [{"type": "site", "name": "index.html", "url": "https://example.com/sites/t-1/index.html"}],
            "metrics": {"duration_s": 12.5, "tool_calls": 3},
            "prompt": "build site",
        }
    }
    res_mock = MagicMock()
    res_mock.Table.return_value = tbl_mock
    monkeypatch.setattr(ddb, "_ddb_resource", lambda: res_mock)
    monkeypatch.setattr(ddb, "append_turn", lambda *a, **kw: None)

    sent = []
    monkeypatch.setattr(telegram, "send_message", lambda tok, cid, txt, **kw: sent.append((cid, txt, kw)))

    out = notify_handler.lambda_handler({"task_id": "t-1", "chat_id": "111", "ok": True}, None)
    assert out["ok"] is True
    assert len(sent) == 1
    assert "https://example.com/sites/t-1/index.html" in sent[0][1]


def test_notify_failure_sends_friendly_apology(monkeypatch):
    monkeypatch.setattr(config, "get_telegram_secret", lambda: {"bot_token": "tok"})
    fake_table = MagicMock()
    fake_table.get_item.return_value = {"Item": {}}
    fake_ddb = MagicMock()
    fake_ddb.Table.return_value = fake_table
    monkeypatch.setattr(notify_handler.ddb, "_ddb_resource", lambda: fake_ddb)
    sent = []
    monkeypatch.setattr(telegram, "send_message", lambda tok, cid, txt, **kw: sent.append((cid, txt)))

    out = notify_handler.lambda_handler({"task_id": "t-fail", "chat_id": "111", "ok": False}, None)
    assert out == {"notified": True, "ok": False}
    assert "t-fail" in sent[0][1]


def test_markdown_to_telegram_html_strips_url_bold_and_formats():
    raw = (
        "Built **NUTECH Cloud Club** with *3 cards* and `openpyxl`.\n"
        "**https://example.com/sites/abc/index.html**"
    )
    out = telegram.markdown_to_telegram_html(raw)
    assert "<b>NUTECH Cloud Club</b>" in out
    assert "<i>3 cards</i>" in out
    assert "<code>openpyxl</code>" in out
    assert "https://example.com/sites/abc/index.html" in out
    assert "index.html**" not in out


def test_notify_compacts_giant_s3_presigned_urls():
    giant = "https://strata-artifacts-test.s3.amazonaws.com/artifacts/t1/confirmation.png?AWSAccessKeyId=ASIA123&Signature=abc&x-amz-security-token=HUGE_TOKEN"
    arts = [{"type": "screenshot", "name": "confirmation.png", "url": giant}]
    raw_msg = notify_handler._format_success_message(f"Done!\n{giant}", arts)
    html_msg = telegram.markdown_to_telegram_html(raw_msg)
    assert ">View confirmation.png</a>" in html_msg
    assert html_msg.count("HUGE_TOKEN") == 1  # only inside href attribute, never visible text
