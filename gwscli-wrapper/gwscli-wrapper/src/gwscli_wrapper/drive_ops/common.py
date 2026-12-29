"""Shared gwscli command runner, validation, and Drive response parsing."""

from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..cli_runner import run_json_command
from ..reading_docs import GwscliError
from .drive_file import DriveFile

DRIVE_SCOPE = "Drive files"
DRIVE_ACTOR = "Drive client"


class GwscliRunner:
    """Resolves gwscli once and runs commands with the configured timeout."""

    def __init__(
        self,
        timeout: float = 60,
        executable: str | None = None,
    ) -> None:
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or timeout <= 0
        ):
            raise GwscliError("timeout must be greater than zero.")
        self.timeout = timeout
        self._executable = executable
        self._resolved_executable: str | None = None

    def cli(self) -> str:
        """Resolve and cache the gwscli executable path once."""
        if self._resolved_executable:
            return self._resolved_executable
        cli = self._executable or shutil.which("gwscli")
        if not cli:
            raise GwscliError(
                "gwscli was not found on PATH; install it before running "
                "Drive operations."
            )
        self._resolved_executable = cli
        return cli

    def run_json(
        self,
        arguments: list[str],
        *,
        operation: str,
        stdin_text: str | None = None,
    ) -> Any:
        """Run a JSON gwscli command with Drive-scoped auth guidance.

        ``arguments`` must include the executable as element 0 because some
        callers reuse this runner for both commands and auth-status output.
        """
        return run_json_command(
            arguments,
            operation=operation,
            timeout=self.timeout,
            auth_scope=DRIVE_SCOPE,
            auth_actor=DRIVE_ACTOR,
            stdin_text=stdin_text,
        )

    def run_process(
        self,
        arguments: list[str],
        *,
        operation: str,
    ) -> subprocess.CompletedProcess[str]:
        """Run a command whose stdout is not JSON (auth status, file download).

        Non-zero exits are returned to the caller, which has operation-specific
        error text; only spawn failures and timeouts raise ``GwscliError``.
        """
        environment = dict(os.environ)
        environment["NO_COLOR"] = "1"
        try:
            return subprocess.run(
                arguments,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                check=False,
                shell=False,
                env=environment,
            )
        except subprocess.TimeoutExpired as error:
            raise GwscliError(
                f"gwscli {operation} timed out after {self.timeout:g} seconds."
            ) from error
        except OSError as error:
            raise GwscliError(f"Unable to run gwscli: {error}") from error


def require_non_empty(value: Any, name: str) -> None:
    """Reject missing, non-string, or whitespace-only input values."""
    if not isinstance(value, str) or not value.strip():
        raise GwscliError(f"{name} must be a non-empty string.")


def require_source_file(source_path: Path) -> Path:
    """Validate that a local upload source exists and is a regular file."""
    try:
        source = Path(source_path)
    except TypeError as error:
        raise GwscliError(
            "source_path must be a valid filesystem path."
        ) from error
    if not source.exists():
        raise GwscliError(f"source_path does not exist: {source}.")
    if not source.is_file():
        raise GwscliError(f"source_path is not a file: {source}.")
    return source


def escape_query_value(value: str) -> str:
    """Escape backslashes and single quotes for Drive's single-quoted query syntax."""
    return value.replace("\\", "\\\\").replace("'", "\\'")


def parse_size(value: Any) -> int | None:
    """Parse a Drive ``fileSize`` value, tolerating numeric strings and malformed input."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value.strip())
        except ValueError:
            return None
    return None


def parse_drive_file(payload: Any) -> DriveFile:
    """Normalize one gwscli Drive response object into a ``DriveFile``.

    Missing optional fields become ``None`` or empty strings so callers never
    need to branch on response shape; a missing ``id`` is a hard error because
    no follow-up operation could target the file.
    """
    if not isinstance(payload, Mapping):
        raise GwscliError(
            "Unexpected Drive response: expected a JSON object."
        )
    file_id = payload.get("id")
    if not isinstance(file_id, str) or not file_id.strip():
        raise GwscliError(
            "Unexpected Drive response: missing non-empty 'id'."
        )
    title = payload.get("title")
    if not isinstance(title, str):
        title = ""
    mime_type = payload.get("mimeType")
    if not isinstance(mime_type, str):
        mime_type = ""
    parent_id = payload.get("parentId")
    if not isinstance(parent_id, str) or not parent_id.strip():
        parent_id = None
    modified_time = payload.get("modifiedTime")
    if not isinstance(modified_time, str) or not modified_time.strip():
        modified_time = None
    view_url = payload.get("viewUrl")
    if not isinstance(view_url, str):
        view_url = ""
    return DriveFile(
        file_id=file_id,
        title=title,
        mime_type=mime_type,
        parent_id=parent_id,
        modified_time=modified_time,
        size_bytes=parse_size(payload.get("fileSize")),
        view_url=view_url,
    )


__all__ = [
    "DRIVE_ACTOR",
    "DRIVE_SCOPE",
    "GwscliRunner",
    "escape_query_value",
    "parse_drive_file",
    "parse_size",
    "require_non_empty",
    "require_source_file",
]
