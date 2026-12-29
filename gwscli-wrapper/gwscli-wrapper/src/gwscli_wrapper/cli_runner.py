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
    """Return True when text looks like a gwscli authentication error."""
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
    """Return manual authorization guidance for an authentication failure."""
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
<<<<<<< HEAD
    confirm: bool = False,
=======
    stdin_text: str | None = None,
>>>>>>> origin/main
) -> Any:
    """Run one gwscli command without a shell and decode its JSON output."""
    if timeout <= 0:
        raise GwscliError("timeout must be greater than zero.")
<<<<<<< HEAD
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
        result = subprocess.run(list(arguments), **kwargs)
=======
    environment = dict(os.environ)
    environment["NO_COLOR"] = "1"
    try:
        result = subprocess.run(
            list(arguments),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            shell=False,
            input=stdin_text,
            env=environment,
        )
>>>>>>> origin/main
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
