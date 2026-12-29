"""Google Drive file copy service."""

from __future__ import annotations

import shutil
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from ..cli_runner import run_json_command
from ..reading_docs import GwscliError


@dataclass(frozen=True)
class CopiedDocument:
    """Result of copying one Drive file."""

    document_id: str
    title: str
    view_url: str
    parent_id: str | None


class DocumentCopier:
    """Copies one existing Drive file through ``gwscli drive copy_file``."""

    def __init__(
        self,
        timeout: float = 30,
        executable: str | None = None,
    ) -> None:
        self._timeout = timeout
        self._executable = executable

    def copy_file(
        self,
        file_id: str,
        title: str,
        *,
        parent_id: str | None = None,
    ) -> CopiedDocument:
        """Copy a Drive file into ``parent_id`` (or the source parent) as ``title``.

        This is a remote mutation; confirmation is supplied on stdin, but the
        caller is responsible for obtaining the user's explicit approval first.
        """
        _require_non_empty(file_id, "file_id")
        _require_non_empty(title, "title")
        if parent_id is not None:
            _require_non_empty(parent_id, "parent_id")
        cli = self._executable or shutil.which("gwscli")
        if not cli:
            raise GwscliError(
                "gwscli was not found on PATH; install it before copying."
            )
        arguments = [
            cli,
            "drive",
            "copy_file",
            "--fileId",
            file_id,
            "--title",
            title,
        ]
        if parent_id is not None:
            arguments.extend(["--parentId", parent_id])
        payload = run_json_command(
            arguments,
            operation="Drive copy",
            timeout=self._timeout,
            auth_scope="Drive copy",
            auth_actor="copier",
            confirm=True,
        )
        return _parse_copied_document(payload, title, parent_id)


def _require_non_empty(value: Any, name: str) -> None:
    """Reject missing, non-string, or whitespace-only input values."""
    if not isinstance(value, str) or not value.strip():
        raise GwscliError(f"{name} must be a non-empty string.")


def _parse_copied_document(
    payload: Any,
    title: str,
    parent_id: str | None,
) -> CopiedDocument:
    """Parse the copy response, falling back to requested title/parent when omitted."""
    if not isinstance(payload, Mapping):
        raise GwscliError("Unexpected Drive copy response: expected a JSON object.")
    document_id = payload.get("id")
    if not isinstance(document_id, str) or not document_id.strip():
        raise GwscliError(
            "Unexpected Drive copy response: missing non-empty 'id'."
        )
    response_title = payload.get("title")
    if not isinstance(response_title, str) or not response_title.strip():
        response_title = title
    view_url = payload.get("viewUrl")
    if not isinstance(view_url, str):
        view_url = ""
    response_parent = payload.get("parentId")
    if not isinstance(response_parent, str) or not response_parent.strip():
        response_parent = parent_id
    return CopiedDocument(
        document_id=document_id,
        title=response_title,
        view_url=view_url,
        parent_id=response_parent,
    )


__all__ = [
    "CopiedDocument",
    "DocumentCopier",
]
