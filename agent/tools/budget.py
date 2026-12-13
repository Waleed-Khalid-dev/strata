"""Shared step-count and wall-clock budget guard for all Strata agent tools."""

from functools import wraps
import threading
import time
from typing import Callable

LIMIT_MESSAGE = "LIMIT REACHED: finish now and report what you have."


class TaskBudget:
    """Tracks tool-call count and elapsed wall-clock time for a single task."""

    def __init__(self, max_calls: int = 25, max_seconds: float = 480.0) -> None:
        self.max_calls = max_calls
        self.max_seconds = max_seconds
        self.started_at = time.monotonic()
        self.calls = 0
        self._lock = threading.Lock()

    @property
    def elapsed_seconds(self) -> float:
        return time.monotonic() - self.started_at

    def try_consume(self) -> bool:
        """Consume one tool-call slot if within call and time limits."""
        with self._lock:
            if self.elapsed_seconds >= self.max_seconds:
                return False
            if self.calls >= self.max_calls:
                return False
            self.calls += 1
            return True

    def enforce(self, fn: Callable) -> Callable:
        """Wrap a tool function so breaches short-circuit with LIMIT_MESSAGE."""

        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not self.try_consume():
                return LIMIT_MESSAGE
            return fn(*args, **kwargs)

        return wrapper
