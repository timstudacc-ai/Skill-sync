"""Drive search, child lookup, and metadata retrieval."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ...reading_docs import GwscliError
from ..common import (
    GwscliRunner,
    escape_query_value,
    parse_drive_file,
    require_non_empty,
)
from ..drive_file import DriveFile


class DriveSearch:
    """Locates Drive files and folders through gwscli search and metadata."""

    def __init__(
        self,
        runner: GwscliRunner | None = None,
        *,
        timeout: float = 60,
        executable: str | None = None,
    ) -> None:
        self._runner = runner or GwscliRunner(
            timeout=timeout, executable=executable
        )

    def search_files(
        self,
        query: str,
        *,
        page_size: int = 100,
    ) -> list[DriveFile]:
        """Return every Drive file matching the query across all pages."""
        require_non_empty(query, "query")
        if (
            isinstance(page_size, bool)
            or not isinstance(page_size, int)
            or not 1 <= page_size <= 1000
        ):
            raise GwscliError("page_size must be between 1 and 1000.")
        files: list[DriveFile] = []
        seen_ids: set[str] = set()
        page_token: str | None = None
        while True:
            arguments = [
                self._runner.cli(),
                "drive",
                "search_files",
                "--query",
                query,
                "--excludeContentSnippets",
                "--pageSize",
                str(page_size),
            ]
            if page_token:
                arguments.extend(["--pageToken", page_token])
            payload = self._runner.run_json(
                arguments, operation="Drive search"
            )
            if not isinstance(payload, Mapping):
                raise GwscliError(
                    "Unexpected Drive search response: expected a JSON object."
                )
            entries = payload.get("files", [])
            if not isinstance(entries, list):
                raise GwscliError(
                    "Unexpected Drive search response: missing 'files' list."
                )
            for entry in entries:
                drive_file = parse_drive_file(entry)
                if drive_file.file_id not in seen_ids:
                    seen_ids.add(drive_file.file_id)
                    files.append(drive_file)
            next_token = payload.get("nextPageToken")
            if not isinstance(next_token, str) or not next_token.strip():
                break
            page_token = next_token
        return files

    def find_child(
        self,
        parent_id: str,
        title: str,
        *,
        mime_type: str | None = None,
    ) -> DriveFile | None:
        """Return the unique direct child with an exact title and MIME type."""
        require_non_empty(parent_id, "parent_id")
        require_non_empty(title, "title")
        if mime_type is not None:
            require_non_empty(mime_type, "mime_type")
        query = (
            f"parentId = '{escape_query_value(parent_id)}' "
            "and trashed = false"
        )
        matches = [
            item
            for item in self.search_files(query)
            if item.title == title
            and (mime_type is None or item.mime_type == mime_type)
        ]
        if not matches:
            return None
        if len(matches) > 1:
            raise GwscliError(
                f"Multiple Drive files match title {title!r} under parent "
                f"{parent_id!r}."
            )
        return matches[0]

    def list_children(self, parent_id: str) -> list[DriveFile]:
        """Return all direct, non-trashed children of a folder."""
        require_non_empty(parent_id, "parent_id")
        query = (
            f"parentId = '{escape_query_value(parent_id)}' "
            "and trashed = false"
        )
        return self.search_files(query)

    def get_file_metadata(self, file_id: str) -> DriveFile:
        """Return metadata for one Drive file."""
        require_non_empty(file_id, "file_id")
        payload = self._runner.run_json(
            [
                self._runner.cli(),
                "drive",
                "get_file_metadata",
                "--fileId",
                file_id,
                "--excludeContentSnippets",
            ],
            operation="Drive metadata read",
        )
        return parse_drive_file(payload)


__all__ = ["DriveSearch"]
