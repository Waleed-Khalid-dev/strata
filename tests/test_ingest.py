"""Unit tests for Phase 2 Telegram ingest Lambda and helpers."""

import json
import os
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

SERVICES_DIR = Path(__file__).resolve().parents[1] / "services"
if str(SERVICES_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICES_DIR))

os.environ.setdefault("TASKS_QUEUE_URL", "https://sqs.us-west-2.amazonaws.com/000000000000/strata-tasks")
os.environ.setdefault("AWS_REGION", "us-west-2")

from common import config, telegram  # noqa: E402
from ingest import handler as ingest_handler  # noqa: E402
from worker_v0 import handler as worker_handler  # noqa: E402


def _make_event(update: dict, secret: str = "sec123") -> dict:
    return {
        "headers": {"x-telegram-bot-api-secret-token": secret},
        "body": json.dumps(update),
    }


@pytest.fixture(autouse=True)
def _mock_runtime(monkeypatch):
    config.reset_caches()
    monkeypatch.setattr(
        config,
        "get_telegram_secret",
        lambda force_refresh=False: {"bot_token": "tok123", "webhook_secret": "sec123"},
    )
    monkeypatch.setattr(config, "get_allowed_chat_ids", lambda force_refresh=False: {"111"})


def test_bad_secret_returns_403():
    ev = _make_event({"update_id": 1}, secret="wrong")
    res = ingest_handler.lambda_handler(ev, None)
    assert res["statusCode"] == 403


def test_unauthorized_chat_sends_chat_id(monkeypatch):
    sent = []
    monkeypatch.setattr(telegram, "send_message", lambda tok, cid, txt: sent.append((cid, txt)))
    sqs_mock = MagicMock()
    monkeypatch.setattr(ingest_handler, "_get_sqs", lambda: sqs_mock)

    ev = _make_event({"update_id": 10, "message": {"chat": {"id": 999}, "text": "hi"}})
    res = ingest_handler.lambda_handler(ev, None)

    assert res["statusCode"] == 200
    assert sent == [(999, "Not authorized. Your chat id is 999")]
    sqs_mock.send_message.assert_not_called()


def test_duplicate_update_does_not_enqueue_twice(monkeypatch):
    seen = set()
    monkeypatch.setattr(
        ingest_handler.ddb,
        "claim_update_id",
        lambda uid: False if uid in seen else (seen.add(uid) or True),
    )
    monkeypatch.setattr(ingest_handler.ddb, "get_latest_task_for_chat", lambda cid: None)
    monkeypatch.setattr(ingest_handler.ddb, "create_task", lambda **kw: kw)
    monkeypatch.setattr(ingest_handler.ddb, "increment_daily_count", lambda cid, max_daily=30: (True, 1))
    monkeypatch.setattr(telegram, "send_message", lambda tok, cid, txt, **kw: 999)
    sqs_mock = MagicMock()
    monkeypatch.setattr(ingest_handler, "_get_sqs", lambda: sqs_mock)

    ev = _make_event({"update_id": 42, "message": {"chat": {"id": 111}, "text": "hello"}})
    res1 = ingest_handler.lambda_handler(ev, None)
    res2 = ingest_handler.lambda_handler(ev, None)

    assert res1["statusCode"] == 200
    assert json.loads(res2["body"]) == {"ok": True, "duplicate": True}
    assert sqs_mock.send_message.call_count == 1


def test_status_command_inline(monkeypatch):
    sent = []
    monkeypatch.setattr(ingest_handler.ddb, "claim_update_id", lambda uid: True)
    monkeypatch.setattr(
        ingest_handler.ddb,
        "get_latest_task_for_chat",
        lambda cid: {"task_id": "t-1", "status": "DONE", "created_at": "2026-12-12T00:00:00Z"},
    )
    monkeypatch.setattr(telegram, "send_message", lambda tok, cid, txt: sent.append(txt))
    sqs_mock = MagicMock()
    monkeypatch.setattr(ingest_handler, "_get_sqs", lambda: sqs_mock)

    ev = _make_event({"update_id": 55, "message": {"chat": {"id": 111}, "text": "/status"}})
    res = ingest_handler.lambda_handler(ev, None)

    assert res["statusCode"] == 200
    assert len(sent) == 1 and "t-1" in sent[0] and "DONE" in sent[0]
    sqs_mock.send_message.assert_not_called()


def test_telegram_chunking():
    chunks = telegram.chunk_text("a" * 5000)
    assert len(chunks) == 2
    assert len(chunks[0]) == 4096 and len(chunks[1]) == 904


def test_daily_cap_blocks_enqueue(monkeypatch):
    sent = []
    monkeypatch.setattr(ingest_handler.ddb, "claim_update_id", lambda uid: True)
    monkeypatch.setattr(ingest_handler.ddb, "get_latest_task_for_chat", lambda cid: None)
    monkeypatch.setattr(ingest_handler.ddb, "increment_daily_count", lambda cid, max_daily=30: (False, 31))
    monkeypatch.setattr(telegram, "send_message", lambda tok, cid, txt: sent.append(txt))
    sqs_mock = MagicMock()
    monkeypatch.setattr(ingest_handler, "_get_sqs", lambda: sqs_mock)

    ev = _make_event({"update_id": 77, "message": {"chat": {"id": 111}, "text": "run task"}})
    res = ingest_handler.lambda_handler(ev, None)
    assert res["statusCode"] == 200
    assert json.loads(res["body"]) == {"ok": True, "capped": True}
    sqs_mock.send_message.assert_not_called()


def test_plain_message_routes_to_waiting_human_task(monkeypatch):
    sent = []
    replies = []
    monkeypatch.setattr(ingest_handler.ddb, "claim_update_id", lambda uid: True)
    monkeypatch.setattr(
        ingest_handler.ddb,
        "get_latest_task_for_chat",
        lambda cid: {"task_id": "task-wait-1234", "status": "WAITING_HUMAN"},
    )
    monkeypatch.setattr(
        ingest_handler.ddb,
        "save_human_reply",
        lambda cid, txt: replies.append((cid, txt)) or "task-wait-1234",
    )
    monkeypatch.setattr(telegram, "send_message", lambda tok, cid, txt, **kw: sent.append(txt))
    sqs_mock = MagicMock()
    monkeypatch.setattr(ingest_handler, "_get_sqs", lambda: sqs_mock)

    ev = _make_event({"update_id": 88, "message": {"chat": {"id": 111}, "text": "buy the red one"}})
    res = ingest_handler.lambda_handler(ev, None)
    assert res["statusCode"] == 200
    assert json.loads(res["body"]) == {"ok": True, "routed_reply": "task-wait-1234"}
    assert replies == [(111, "buy the red one")]
    sqs_mock.send_message.assert_not_called()


def test_worker_builds_chat_messages():
    history = [
        {"role": "user", "text": "hi"},
        {"role": "assistant", "text": "hello"},
    ]
    msgs = worker_handler._build_chat_messages(history, "new prompt")
    assert [m["role"] for m in msgs] == ["system", "user", "assistant", "user"]
    assert msgs[-1]["content"] == "new prompt"
