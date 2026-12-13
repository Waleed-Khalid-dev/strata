"""Runtime configuration loaders for Secrets Manager and SSM Parameter Store."""

import json
import os
import time
from typing import Optional
import boto3

REGION = os.environ.get("AWS_REGION", "us-west-2")
SECRET_NAME = os.environ.get("TELEGRAM_SECRET_NAME", "strata/telegram")
LLM_SECRET_NAME = os.environ.get("LLM_SECRET_NAME", "strata/llm")
ALLOWLIST_PARAM = os.environ.get("ALLOWED_CHAT_IDS_PARAM", "/strata/allowed_chat_ids")

_secret_cache: Optional[dict[str, str]] = None
_llm_secret_cache: Optional[dict[str, str]] = None
_allowlist_cache: tuple[float, set[str]] = (0.0, set())
_ALLOWLIST_TTL_SEC = 15.0


def _sm_client():
    return boto3.client("secretsmanager", region_name=REGION)


def _ssm_client():
    return boto3.client("ssm", region_name=REGION)


def get_telegram_secret(force_refresh: bool = False) -> dict[str, str]:
    """Load and cache bot_token and webhook_secret from Secrets Manager."""
    global _secret_cache
    if _secret_cache is None or force_refresh:
        resp = _sm_client().get_secret_value(SecretId=SECRET_NAME)
        _secret_cache = json.loads(resp["SecretString"])
    return _secret_cache


def get_allowed_chat_ids(force_refresh: bool = False) -> set[str]:
    """Load allowlisted Telegram chat IDs from SSM with a short TTL cache."""
    global _allowlist_cache
    now = time.monotonic()
    cached_at, cached_ids = _allowlist_cache
    if not force_refresh and (now - cached_at) < _ALLOWLIST_TTL_SEC:
        return cached_ids

    resp = _ssm_client().get_parameter(Name=ALLOWLIST_PARAM)
    raw = resp["Parameter"]["Value"]
    parsed = {
        part.strip()
        for part in raw.split(",")
        if part.strip() and part.strip().upper() != "UNSET"
    }
    _allowlist_cache = (now, parsed)
    return parsed


def get_llm_secret(force_refresh: bool = False) -> dict[str, str]:
    """Load and cache LLM API credentials from Secrets Manager."""
    global _llm_secret_cache
    if _llm_secret_cache is None or force_refresh:
        resp = _sm_client().get_secret_value(SecretId=LLM_SECRET_NAME)
        _llm_secret_cache = json.loads(resp["SecretString"])
    return _llm_secret_cache


def reset_caches() -> None:
    """Clear in-memory config caches (intended for unit tests)."""
    global _secret_cache, _llm_secret_cache, _allowlist_cache
    _secret_cache = None
    _llm_secret_cache = None
    _allowlist_cache = (0.0, set())
