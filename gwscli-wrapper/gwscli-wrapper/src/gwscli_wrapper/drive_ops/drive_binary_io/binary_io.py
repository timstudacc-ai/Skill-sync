"""Binary Drive file creation and revision updates."""

from __future__ import annotations

from pathlib import Path

from ..common import (
    GwscliRunner,
    parse_drive_file,
    require_non_empty,
    require_source_file,
)
from ..drive_file import DriveFile


class DriveBinaryIO:
    """Creates and updates binary Drive file revisions."""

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

    def create_binary_file(
        self,
        title: str,
        *,
        parent_id: str,
        source_path: Path,
        content_mime_type: str,
    ) -> DriveFile:
        """Create a file from a local binary source without conversion."""
        require_non_empty(title, "title")
        require_non_empty(parent_id, "parent_id")
        require_non_empty(content_mime_type, "content_mime_type")
        source = require_source_file(source_path)
        payload = self._runner.run_json(
            [
                self._runner.cli(),
                "drive",
                "create_file",
                "--title",
                title,
                "--parentId",
                parent_id,
                "--filePath",
                str(source),
                "--contentMimeType",
                content_mime_type,
                "--disableConversionToGoogleType",
            ],
            operation="Drive file creation",
        )
        return parse_drive_file(payload)

    def replace_binary_file(
        self,
        file_id: str,
        *,
        source_path: Path,
        content_mime_type: str,
    ) -> None:
        """Upload a new binary revision for an existing blob file."""
        require_non_empty(file_id, "file_id")
        require_non_empty(content_mime_type, "content_mime_type")
        source = require_source_file(source_path)
        self._runner.run_json(
            [
                self._runner.cli(),
                "drive",
                "upload_file_revision",
                "--fileId",
                file_id,
                "--filePath",
                str(source),
                "--contentMimeType",
                content_mime_type,
            ],
            operation="Drive content replacement",
        )


__all__ = ["DriveBinaryIO"]
