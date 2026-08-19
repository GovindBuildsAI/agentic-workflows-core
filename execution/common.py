"""Shared plumbing for every execution script.

Every script in execution/ is a CLI tool that prints one JSON object to stdout
and exits 0 on success, non-zero on failure. That contract is what lets the
orchestration layer (the agent) call these deterministically and parse results
without guessing.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, NoReturn

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TMP_DIR = PROJECT_ROOT / ".tmp"

load_dotenv(PROJECT_ROOT / ".env")


class ExecutionError(Exception):
    """Raised by the importable functions in execution/.

    CLI entrypoints catch this and turn it into a `fail()` JSON payload; the
    Modal webhook catches it and feeds the message back to the model as a tool
    error. Library code must raise this rather than calling fail(), which
    exits the process.
    """

    def __init__(self, message: str, code: str = "error") -> None:
        super().__init__(message)
        self.code = code


def tmp_path(*parts: str) -> Path:
    """Path inside .tmp/, creating parent directories as needed."""
    path = TMP_DIR.joinpath(*parts)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name, default)
    return value.strip() if isinstance(value, str) else value


def require_env(*names: str) -> list[str]:
    """Return the values of the named env vars, or fail with a clear message."""
    values, missing = [], []
    for name in names:
        value = env(name)
        if not value:
            missing.append(name)
        values.append(value)
    if missing:
        fail(
            f"Missing required environment variable(s): {', '.join(missing)}. "
            f"Add them to {PROJECT_ROOT / '.env'} (see .env.example).",
            code="missing_env",
        )
    return values


def emit(payload: dict[str, Any]) -> NoReturn:
    """Print a success result as JSON and exit 0."""
    print(json.dumps({"ok": True, **payload}, indent=2, default=str))
    sys.exit(0)


def fail(message: str, code: str = "error", **extra: Any) -> NoReturn:
    """Print a structured failure to stdout and exit 1.

    Failures go to stdout as JSON (not just stderr) so the orchestrator reads
    one format either way and can act on `code` without parsing a traceback.
    """
    print(
        json.dumps(
            {"ok": False, "error_code": code, "error": message, **extra}, indent=2
        )
    )
    print(f"ERROR [{code}]: {message}", file=sys.stderr)
    sys.exit(1)


def read_json(path: str | Path) -> Any:
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: str | Path, data: Any) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, default=str)
    return path
