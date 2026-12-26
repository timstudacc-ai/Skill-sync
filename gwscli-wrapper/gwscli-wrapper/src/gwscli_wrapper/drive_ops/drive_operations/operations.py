"""Composed facade for generic Google Drive operations."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from ...reading_docs import GwscliError
from ..common import (
    GwscliRunner,
    parse_drive_file,
    require_non_empty,
)
from ..drive_binary_io import DriveBinaryIO
from ..drive_client import DriveClient
from ..drive_file import DriveFile
from ..drive_search import DriveSearch
from ..drive_text_io import DriveTextIO


class DriveOperations:
    """Composes authentication, search, text I/O, and binary I/O services."""

    def __init__(
        self,
        timeout: float = 60,
        executable: str | None = None,
    ) -> None:
        runner = GwscliRunner(timeout=timeout, executable=executable)
        self.auth = DriveClient(runner)
        self.search = DriveSearch(runner)
        self.text_io = DriveTextIO(runner)
        self.binary_io = DriveBinaryIO(runner)
        self._runner = runner

    def check_auth(self) -> None:
        """Verify that gwscli reports an authenticated user."""
        self.auth.check_auth()

    def search_files(
        self,
        query: str,
        *,
        page_size: int = 100,
    ) -> list[DriveFile]:
        """Return every Drive file matching the query across all pages."""
        return self.search.search_files(query, page_size=page_size)

    def find_child(
        self,
        parent_id: str,
        title: str,
        *,
        mime_type: str | None = None,
    ) -> DriveFile | None:
        """Return the unique direct child with an exact title and MIME type."""
        return self.search.find_child(
            parent_id, title, mime_type=mime_type
        )

    def list_children(self, parent_id: str) -> list[DriveFile]:
        """Return all direct, non-trashed children of a folder."""
        return self.search.list_children(parent_id)

    def get_file_metadata(self, file_id: str) -> DriveFile:
        """Return metadata for one Drive file."""
        return self.search.get_file_metadata(file_id)

    def create_folder(
        self,
        title: str,
        *,
        parent_id: str,
    ) -> DriveFile:
        """Create a folder under an explicit parent folder."""
        require_non_empty(title, "title")
        require_non_empty(parent_id, "parent_id")
        payload = self._runner.run_json(
            [
                self._runner.cli(),
                "drive",
                "create_file",
                "--title",
                title,
                "--parentId",
                parent_id,
                "--contentMimeType",
                "application/vnd.google-apps.folder",
            ],
            operation="Drive folder creation",
        )
        return parse_drive_file(payload)

    def create_text_file(
        self,
        title: str,
        *,
        parent_id: str,
        text: str,
        content_mime_type: str,
        convert_to_google_type: bool,
    ) -> DriveFile:
        """Create a file from text content with optional type conversion."""
        return self.text_io.create_text_file(
            title,
            parent_id=parent_id,
            text=text,
            content_mime_type=content_mime_type,
            convert_to_google_type=convert_to_google_type,
        )

    def create_binary_file(
        self,
        title: str,
        *,
        parent_id: str,
        source_path: Path,
        content_mime_type: str,
    ) -> DriveFile:
        """Create a file from a local binary source without conversion."""
        return self.binary_io.create_binary_file(
            title,
            parent_id=parent_id,
            source_path=source_path,
            content_mime_type=content_mime_type,
        )

    def replace_text_file(
        self,
        file_id: str,
        *,
        text: str,
        content_mime_type: str,
    ) -> None:
        """Upload a new text revision for an existing blob file."""
        self.text_io.replace_text_file(
            file_id, text=text, content_mime_type=content_mime_type
        )

    def replace_binary_file(
        self,
        file_id: str,
        *,
        source_path: Path,
        content_mime_type: str,
    ) -> None:
        """Upload a new binary revision for an existing blob file."""
        self.binary_io.replace_binary_file(
            file_id,
            source_path=source_path,
            content_mime_type=content_mime_type,
        )

    def download_text(self, file_id: str) -> str:
        """Download a Drive file and decode its bytes as UTF-8 text."""
        return self.text_io.download_text(file_id)

    def trash_file(
        self,
        file_id: str,
        *,
        confirm: bool = False,
    ) -> None:
        """Move a Drive file to trash after explicit confirmation."""
        if confirm is not True:
            raise GwscliError(
                "Trashing a Drive file requires explicit confirmation; "
                "pass confirm=True."
            )
        require_non_empty(file_id, "file_id")
        payload = self._runner.run_json(
            [
                self._runner.cli(),
                "drive",
                "trash_file",
                "--fileId",
                file_id,
            ],
            operation="Drive trash",
            stdin_text="ALLOW_ONCE\n",
        )
        if not isinstance(payload, Mapping) or payload:
            raise GwscliError(
                "Unexpected Drive trash response: expected an empty JSON object."
            )


__all__ = ["DriveOperations"]
