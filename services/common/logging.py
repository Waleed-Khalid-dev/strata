"""Lightweight JSON structured logging helper for Strata Lambdas."""

import json
import logging
import sys
from typing import Any


def get_logger(name: str) -> logging.Logger:
    """Return a configured stdout logger."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    return logger


def log_event(logger: logging.Logger, event: str, **fields: Any) -> None:
    """Emit a single-line structured JSON log record."""
    payload = {"event": event, **fields}
    logger.info(json.dumps(payload, default=str))
