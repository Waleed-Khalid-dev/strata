"""Serve private S3 sites/{task_id}/* files over HTTPS via API Gateway HTTP API."""

import base64
import os
from typing import Any
import boto3
from botocore.exceptions import ClientError

REGION = os.environ.get("AWS_REGION", "us-west-2")
TEXT_PREFIXES = ("text/", "application/javascript", "application/json", "image/svg+xml")

_s3 = None


def _get_s3():
    global _s3
    if _s3 is None:
        _s3 = boto3.client("s3", region_name=REGION)
    return _s3


def _is_text(content_type: str) -> bool:
    ct = (content_type or "").lower()
    return any(ct.startswith(p) for p in TEXT_PREFIXES)


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Read an object strictly under sites/ in the private artifacts bucket."""
    proxy = ((event.get("pathParameters") or {}).get("proxy") or "").lstrip("/")
    parts = [p for p in proxy.split("/") if p]
    if not parts or any(p in {".", ".."} for p in parts):
        return {"statusCode": 400, "headers": {"Content-Type": "text/plain"}, "body": "Invalid path"}

    key = f"sites/{'/'.join(parts)}"
    bucket = os.environ["ARTIFACT_BUCKET"]

    try:
        obj = _get_s3().get_object(Bucket=bucket, Key=key)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code in {"NoSuchKey", "404", "AccessDenied"}:
            return {"statusCode": 404, "headers": {"Content-Type": "text/plain"}, "body": "Not found"}
        raise

    content_type = obj.get("ContentType") or "application/octet-stream"
    raw = obj["Body"].read()
    headers = {
        "Content-Type": content_type,
        "Cache-Control": "public, max-age=300",
    }

    if _is_text(content_type):
        return {
            "statusCode": 200,
            "headers": headers,
            "body": raw.decode("utf-8", errors="replace"),
        }
    return {
        "statusCode": 200,
        "headers": headers,
        "isBase64Encoded": True,
        "body": base64.b64encode(raw).decode("ascii"),
    }
