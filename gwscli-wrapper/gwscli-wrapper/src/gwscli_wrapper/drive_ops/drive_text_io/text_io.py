"""Text Drive file creation, revision updates, and downloads."""

from __future__ import annotations

import tempfile
from pathlib import Path

from ...cli_runner import auth_guidance, is_auth_message
from ...reading_docs import GwscliError
from ..common import (
    DRIVE_ACTOR,
    DRIVE_SCOPE,
    GwscliRunner,
    parse_drive_file,
    require_non_empty,
)
from ..drive_file import DriveFile


class DriveTextIO:
    """Creates, updates, and downloads text Drive files."""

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
        require_non_empty(title, "title")
        require_non_empty(parent_id, "parent_id")
        require_non_empty(content_mime_type, "content_mime_type")
        if not isinstance(text, str):
            raise GwscliError("text must be a string.")
        arguments = [
            self._runner.cli(),
            "drive",
            "create_file",
            "--title",
            title,
            "--parentId",
            parent_id,
        ]
        temporary_dir: tempfile.TemporaryDirectory[str] | None = None
        if len(text.encode("utf-8")) > 64 * 1024:
            temporary_dir = tempfile.TemporaryDirectory()
            source_path = Path(temporary_dir.name) / "content"
            source_path.write_text(text, encoding="utf-8")
            arguments.extend(["--filePath", str(source_path)])
        else:
            arguments.extend(["--textContent", text])
        arguments.extend(["--contentMimeType", content_mime_type])
        if not convert_to_google_type:
            arguments.append("--disableConversionToGoogleType")
        try:
            payload = self._runner.run_json(
                arguments, operation="Drive file creation"
            )
        finally:
            if temporary_dir is not None:
                temporary_dir.cleanup()
        return parse_drive_file(payload)

    def replace_text_file(
        self,
        file_id: str,
        *,
        text: str,
        content_mime_type: str,
    ) -> None:
        """Upload a new text revision for an existing blob file."""
        require_non_empty(file_id, "file_id")
        require_non_empty(content_mime_type, "content_mime_type")
        if not isinstance(text, str):
            raise GwscliError("text must be a string.")
        arguments = [
            self._runner.cli(),
            "drive",
            "upload_file_revision",
            "--fileId",
            file_id,
        ]
        temporary_dir: tempfile.TemporaryDirectory[str] | None = None
        if len(text.encode("utf-8")) > 64 * 1024:
            temporary_dir = tempfile.TemporaryDirectory()
            source_path = Path(temporary_dir.name) / "content"
            source_path.write_text(text, encoding="utf-8")
            arguments.extend(["--filePath", str(source_path)])
        else:
            arguments.extend(["--textContent", text])
        arguments.extend(["--contentMimeType", content_mime_type])
        try:
            self._runner.run_json(
                arguments,
                operation="Drive content replacement",
            )
        finally:
            if temporary_dir is not None:
                temporary_dir.cleanup()

    def download_text(self, file_id: str) -> str:
        """Download a Drive file and decode its bytes as UTF-8 text."""
        require_non_empty(file_id, "file_id")
        with tempfile.TemporaryDirectory() as temporary_dir:
            destination = Path(temporary_dir) / "content"
            result = self._runner.run_process(
                [
                    self._runner.cli(),
                    "drive",
                    "download_file_content",
                    "--fileId",
                    file_id,
                    "--destinationPath",
                    str(destination),
                ],
                operation="Drive download",
            )
            if result.returncode:
                detail = result.stderr.strip() or result.stdout.strip()
                message = (
                    "gwscli Drive download failed with exit code "
                    f"{result.returncode}"
                )
                if detail:
                    message += f": {detail}"
                if is_auth_message(message):
                    message += ". " + auth_guidance(
                        "Drive download",
                        scope=DRIVE_SCOPE,
                        actor=DRIVE_ACTOR,
                    )
                raise GwscliError(message)
            try:
                raw = destination.read_bytes()
            except OSError as error:
                raise GwscliError(
                    f"Unable to read downloaded content for file "
                    f"{file_id}: {error}"
                ) from error
            try:
                return raw.decode("utf-8")
            except UnicodeDecodeError as error:
                raise GwscliError(
                    f"Downloaded content for file {file_id} is not valid "
                    f"UTF-8: {error}"
                ) from error


__all__ = ["DriveTextIO"]
