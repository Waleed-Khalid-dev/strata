"""Isolated per-task code, file, and shell tools for the Strata Fargate agent."""

from pathlib import Path
import subprocess
import sys
from typing import Callable

from strands import tool

from agent.tools.budget import TaskBudget

MAX_OUTPUT_CHARS = 8000
CMD_TIMEOUT_SECONDS = 60


def _truncate(text: str, limit: int = MAX_OUTPUT_CHARS) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n... [truncated {len(text) - limit} chars]"


def _safe_path(workdir: Path, rel_path: str) -> Path:
    base = workdir.resolve()
    target = (base / rel_path).resolve()
    if target != base and base not in target.parents:
        raise ValueError(f"Path escapes task workspace: {rel_path}")
    return target


def make_code_tools(workdir: Path, budget: TaskBudget) -> list[Callable]:
    """Create Strands @tool functions scoped to `workdir` under `budget`."""
    workdir.mkdir(parents=True, exist_ok=True)

    @tool
    @budget.enforce
    def write_file(path: str, content: str) -> str:
        """Write text content to a file inside the task workspace.

        Args:
            path: Relative path inside the workspace (e.g. 'site/index.html').
            content: Full UTF-8 text content to write.
        """
        target = _safe_path(workdir, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return f"Wrote {len(content)} chars to {path}"

    @tool
    @budget.enforce
    def read_file(path: str) -> str:
        """Read UTF-8 text content from a file inside the task workspace.

        Args:
            path: Relative path inside the workspace.
        """
        target = _safe_path(workdir, path)
        if not target.exists():
            return f"File not found: {path}"
        return _truncate(target.read_text(encoding="utf-8", errors="replace"))

    @tool
    @budget.enforce
    def list_files(subdir: str = ".") -> str:
        """List files inside a workspace directory.

        Args:
            subdir: Relative directory path inside the workspace (default '.').
        """
        target = _safe_path(workdir, subdir)
        if not target.exists():
            return f"Directory not found: {subdir}"
        entries = sorted(
            str(p.relative_to(workdir.resolve())).replace("\\", "/")
            for p in target.rglob("*")
            if p.is_file()
        )
        return "\n".join(entries) if entries else "(empty)"

    @tool
    @budget.enforce
    def run_python(code: str) -> str:
        """Execute Python 3.12 code inside the task workspace and return stdout/stderr.

        Args:
            code: Python source code to execute.
        """
        proc = subprocess.run(
            [sys.executable, "-c", code],
            cwd=str(workdir),
            capture_output=True,
            text=True,
            timeout=CMD_TIMEOUT_SECONDS,
        )
        combined = proc.stdout
        if proc.stderr:
            combined += f"\n[stderr]\n{proc.stderr}"
        header = f"[exit {proc.returncode}]\n"
        return _truncate(header + combined.strip())

    @tool
    @budget.enforce
    def run_shell(command: str) -> str:
        """Run a shell command inside the task workspace (60s timeout).

        Args:
            command: Shell command string to execute.
        """
        proc = subprocess.run(
            command,
            shell=True,
            cwd=str(workdir),
            capture_output=True,
            text=True,
            timeout=CMD_TIMEOUT_SECONDS,
        )
        combined = proc.stdout
        if proc.stderr:
            combined += f"\n[stderr]\n{proc.stderr}"
        header = f"[exit {proc.returncode}]\n"
        return _truncate(header + combined.strip())

    return [write_file, read_file, list_files, run_python, run_shell]
