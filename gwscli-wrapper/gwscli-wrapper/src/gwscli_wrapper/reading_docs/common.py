"""Shared command execution for read-only gwscli operations."""

from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any

from ..confirmation import ALLOW_ONCE_INPUT


class GwscliError(RuntimeError):
    """Raised when a gwscli wrapper operation cannot be completed or parsed."""


def run_gwscli_json(
    arguments: list[str],
    *,
    operation: str,
    timeout: float,
    executable: str | None = None,
    confirm: bool = False,
) -> Any:
    """Run one gwscli command without a shell and decode its JSON response.

    The executable defaults to ``gwscli`` on PATH; ``executable`` lets callers
    and tests pin a different binary. ``confirm`` feeds ``ALLOW_ONCE`` to the
    stdin prompt used by gwscli mutations. Timeouts, non-zero exits, and
    invalid JSON become ``GwscliError``.
    """
    if timeout <= 0:
        raise GwscliError("timeout must be greater than zero.")

    cli = executable or shutil.which("gwscli")
    if not cli:
        raise GwscliError("gwscli was not found on PATH; install it before reading.")

    kwargs: dict[str, Any] = {
        "capture_output": True,
        "text": True,
        "timeout": timeout,
        "check": False,
        "shell": False,
    }
    if confirm:
        kwargs["input"] = ALLOW_ONCE_INPUT
    try:
        result = subprocess.run([cli, *arguments], **kwargs)
    except subprocess.TimeoutExpired as error:
        raise GwscliError(
            f"gwscli {operation} timed out after {timeout:g} seconds."
        ) from error
    except OSError as error:
        raise GwscliError(f"Unable to run gwscli: {error}") from error

    if result.returncode:
        detail = result.stderr.strip()
        message = f"gwscli {operation} failed with exit code {result.returncode}"
        if detail:
            message += f": {detail}"
        message += ". If this is an authentication or access error, authorize the read command manually."
        raise GwscliError(message)

    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise GwscliError(
            f"gwscli returned invalid JSON for the {operation}."
        ) from error
