"""Shared gwscli JSON command runner and authentication error helpers."""

from __future__ import annotations

import json
import os
import re
import subprocess
from collections.abc import Mapping, Sequence
from typing import Any

from .confirmation import ALLOW_ONCE_INPUT
from .reading_docs import GwscliError


def is_auth_message(text: str) -> bool:
    """Return True when text looks like a gwscli authentication error.

    Matches known OAuth vocabulary and bare HTTP 401/403 statuses so callers
    can replace opaque failures with manual authorization steps. It is a
    heuristic and may match unrelated prose containing those markers.
    """
    lowered = text.lower()
    markers = (
        "failed to obtain token",
        "invalid_grant",
        "invalid_rapt",
        "unauthorized_client",
        "insufficient permissions",
        "caller does not have permission",
        "permission denied",
        "forbidden",
        "credential",
        "login",
        "scope",
        "oauth",
        "unauthenticated",
        "unauthorized",
        "authentication",
    )
    if any(marker in lowered for marker in markers):
        return True
    return re.search(r"(?<!\w)(401|403)(?!\w)", lowered) is not None


def auth_guidance(
    operation: str,
    *,
    scope: str = "Docs read/update",
    actor: str = "writer",
) -> str:
    """Return manual authorization guidance for an authentication failure.

    The wrapper never starts ``gwscli auth login``; callers must run it in
    their own terminal because the login is interactive.
    """
    return (
        f"gwscli {operation} failed with an authentication or access error. "
        f"Authorize {scope} access manually in your own terminal "
        f"(for example `gwscli auth login` followed by the {scope} "
        f"command), then rerun this {actor}. The {actor} never starts "
        "authentication automatically."
    )


def run_json_command(
    arguments: Sequence[str],
    *,
    operation: str,
    timeout: float,
    auth_scope: str = "Docs read/update",
    auth_actor: str = "writer",
    confirm: bool = False,
    stdin_text: str | None = None,
) -> Any:
    """Run one gwscli command without a shell and decode its JSON output.

    Non-zero exits, timeouts, invalid JSON, and ``isError`` payloads raise
    ``GwscliError``; auth-looking failures get manual guidance appended.
    ``confirm`` or ``stdin_text`` supplies the stdin answer for mutation
    prompts. ``NO_COLOR=1`` is forced so error text stays clean for logs.
    """
    if timeout <= 0:
        raise GwscliError("timeout must be greater than zero.")
    environment = dict(os.environ)
    environment["NO_COLOR"] = "1"
    kwargs: dict[str, Any] = {
        "capture_output": True,
        "text": True,
        "timeout": timeout,
        "check": False,
        "shell": False,
        "env": environment,
    }
    if stdin_text is not None:
        kwargs["input"] = stdin_text
    elif confirm:
        kwargs["input"] = ALLOW_ONCE_INPUT
    try:
        result = subprocess.run(list(arguments), **kwargs)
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
        if is_auth_message(message):
            message += ". " + auth_guidance(
                operation, scope=auth_scope, actor=auth_actor
            )
        raise GwscliError(message)

    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise GwscliError(
            f"gwscli returned invalid JSON for the {operation}."
        ) from error
    if isinstance(payload, Mapping) and payload.get("isError"):
        message = f"gwscli {operation} reported an error: {payload!r}."
        if is_auth_message(message):
            message += " " + auth_guidance(
                operation, scope=auth_scope, actor=auth_actor
            )
        raise GwscliError(message)
    return payload


__all__ = [
    "auth_guidance",
    "is_auth_message",
    "run_json_command",
]
