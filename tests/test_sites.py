"""Unit tests for the HTTPS static-site S3 proxy Lambda (strata-sites)."""

import io
import os
import sys
from pathlib import Path
from unittest.mock import MagicMock

SERVICES_DIR = Path(__file__).resolve().parents[1] / "services"
if str(SERVICES_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICES_DIR))

os.environ.setdefault("ARTIFACT_BUCKET", "strata-artifacts-test")

from sites import handler as sites_handler  # noqa: E402


def test_sites_serves_html_under_sites_prefix(monkeypatch):
    s3_mock = MagicMock()
    s3_mock.get_object.return_value = {
        "ContentType": "text/html; charset=utf-8",
        "Body": io.BytesIO(b"<h1>Cloud Club</h1>"),
    }
    monkeypatch.setattr(sites_handler, "_get_s3", lambda: s3_mock)

    res = sites_handler.lambda_handler({"pathParameters": {"proxy": "t1/index.html"}}, None)
    assert res["statusCode"] == 200
    assert "Cloud Club" in res["body"]
    s3_mock.get_object.assert_called_once_with(Bucket="strata-artifacts-test", Key="sites/t1/index.html")


def test_sites_blocks_path_traversal():
    res = sites_handler.lambda_handler({"pathParameters": {"proxy": "../artifacts/secret.txt"}}, None)
    assert res["statusCode"] == 400
