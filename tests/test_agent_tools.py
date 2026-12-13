"""Unit tests for Strata agent budget, code tools, and artifact tools."""

import sys
import time
from pathlib import Path
from unittest.mock import MagicMock

import pytest

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from agent.tools.artifacts import make_artifact_tools  # noqa: E402
from agent.tools.browser_tools import BrowserSession  # noqa: E402
from agent.tools.budget import LIMIT_MESSAGE, TaskBudget  # noqa: E402
from agent.tools.code_tools import make_code_tools  # noqa: E402
from agent.tools.kv import make_kv_tools  # noqa: E402


def _by_name(tools):
    return {t.__name__: t for t in tools}


def test_budget_enforces_call_limit():
    budget = TaskBudget(max_calls=2, max_seconds=60.0)

    @budget.enforce
    def ping():
        return "pong"

    assert ping() == "pong"
    assert ping() == "pong"
    assert ping() == LIMIT_MESSAGE
    assert budget.calls == 2


def test_budget_enforces_wall_clock():
    budget = TaskBudget(max_calls=10, max_seconds=0.01)
    time.sleep(0.02)

    @budget.enforce
    def ping():
        return "pong"

    assert ping() == LIMIT_MESSAGE


def test_code_tools_file_and_python_roundtrip(tmp_path: Path):
    budget = TaskBudget(max_calls=10)
    tools = _by_name(make_code_tools(tmp_path, budget))

    assert "Wrote" in tools["write_file"]("sub/hello.txt", "hello strata")
    assert tools["read_file"]("sub/hello.txt") == "hello strata"
    assert "sub/hello.txt" in tools["list_files"](".")

    py_out = tools["run_python"]("print(2 + 2)")
    assert "[exit 0]" in py_out and "4" in py_out


def test_code_tools_block_path_traversal(tmp_path: Path):
    budget = TaskBudget(max_calls=10)
    tools = _by_name(make_code_tools(tmp_path, budget))
    with pytest.raises(ValueError):
        tools["read_file"]("../outside.txt")


def test_artifact_tools_upload_and_publish(tmp_path: Path):
    (tmp_path / "report.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    site_dir = tmp_path / "site"
    site_dir.mkdir()
    (site_dir / "index.html").write_text("<h1>Cloud Club</h1>", encoding="utf-8")
    (site_dir / "style.css").write_text("body { color: #111; }", encoding="utf-8")

    s3_mock = MagicMock()
    s3_mock.generate_presigned_url.return_value = "https://s3.example/presigned/report.csv"

    artifacts_out = []
    budget = TaskBudget(max_calls=10)
    tools = _by_name(
        make_artifact_tools(
            workdir=tmp_path,
            task_id="task-123",
            bucket="strata-artifacts-test",
            site_base_url="https://d123.cloudfront.net",
            budget=budget,
            artifacts_out=artifacts_out,
            s3_client=s3_mock,
        )
    )

    file_url = tools["save_artifact"]("report.csv")
    assert file_url == "https://s3.example/presigned/report.csv"

    site_url = tools["publish_site"]("site")
    assert site_url == "https://d123.cloudfront.net/task-123/index.html"
    assert s3_mock.upload_file.call_count == 3
    assert len(artifacts_out) == 2


def test_kv_tools_get_and_set():
    store = {}
    tbl = MagicMock()
    tbl.get_item.side_effect = lambda Key: {"Item": store[Key["key"]]} if Key["key"] in store else {}
    tbl.put_item.side_effect = lambda Item: store.__setitem__(Item["key"], Item)

    budget = TaskBudget(max_calls=10)
    tools = _by_name(make_kv_tools("chat-1", "strata-kv", budget, ddb_table=tbl))

    assert tools["kv_get"]("light_price").startswith("NOT_FOUND")
    assert "Saved" in tools["kv_set"]("light_price", "£51.77")
    assert tools["kv_get"]("light_price") == "£51.77"


def test_browser_session_pins_all_ops_and_close_to_one_thread():
    import threading

    seen_threads = []
    fake_browser = MagicMock()
    fake_pw = MagicMock()

    def _record_close():
        seen_threads.append(threading.get_ident())

    fake_browser.close.side_effect = _record_close
    fake_pw.stop.side_effect = _record_close

    session = BrowserSession()

    def _fake_ensure():
        seen_threads.append(threading.get_ident())
        session._browser = fake_browser
        session._pw = fake_pw
        session._page = "fake-page"
        return session._page

    session._ensure_page = _fake_ensure

    # Call run() from a separate worker thread (simulating Strands tool executor)
    def _worker_call():
        res = session.run(lambda p: (p, threading.get_ident()))
        assert res[0] == "fake-page"
        seen_threads.append(res[1])

    t = threading.Thread(target=_worker_call)
    t.start()
    t.join()

    # Close from main thread
    session.close()

    assert len(seen_threads) == 4
    assert len(set(seen_threads)) == 1
    assert seen_threads[0] != threading.get_ident()
