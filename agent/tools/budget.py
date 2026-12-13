"""Shared step-count, wall-clock, cancel, and takeover guard for all Strata agent tools."""

from functools import wraps
import threading
import time
from typing import Callable, Optional

LIMIT_MESSAGE = "LIMIT REACHED: finish now and report what you have."


class TaskCancelled(Exception):
    """Raised when the user drops/cancels an active task via /stop or the Live Viewer."""


class TaskBudget:
    """Tracks tool-call count, wall-clock time, live progress, cancel, and human takeover."""

    def __init__(
        self,
        max_calls: int = 35,
        max_seconds: float = 540.0,
        on_tool_call: Optional[Callable[[int, str], None]] = None,
        before_tool_call: Optional[Callable[[str], None]] = None,
    ) -> None:
        self.max_calls = max_calls
        self.max_seconds = max_seconds
        self.started_at = time.monotonic()
        self.calls = 0
        self._lock = threading.Lock()
        self._on_tool_call = on_tool_call
        self._before_tool_call = before_tool_call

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
        """Wrap a tool function so breaches short-circuit and cancel/takeover pause cleanly."""

        @wraps(fn)
        def wrapper(*args, **kwargs):
            if self._before_tool_call is not None:
                self._before_tool_call(fn.__name__)
            if not self.try_consume():
                return LIMIT_MESSAGE
            if self._on_tool_call is not None:
                try:
                    self._on_tool_call(self.calls, fn.__name__)
                except Exception:
                    pass
            return fn(*args, **kwargs)

        return wrapper
