from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from gwscli_wrapper.drive_ops import DriveOperations
from gwscli_wrapper.reading_docs import GwscliError

from ..domain.errors import (
    AuthenticationError,
    DocumentRenderError,
    ExternalToolError,
    RemoteStateError,
)
from ..domain.models import DriveFile, FileKind, LocalFile, OrphanFile
from ..writing.document_writer import MarkdownDocumentWriter
from .errors import translate_drive_error
from .repository import LayerRepository

DOCUMENT_MIME_TYPE = "application/vnd.google-apps.document"
PDF_MIME_TYPE = "application/pdf"


@dataclass(frozen=True)
class DriveAction:
    relative_path: str
    action: str
    drive_file_id: str | None = None
    error_code: str | None = None
    error_message: str = ""


class DriveReplicator:
    def __init__(
        self,
        drive: DriveOperations,
        repository: LayerRepository,
        doc_writer: MarkdownDocumentWriter,
    ) -> None:
        self._drive = drive
        self._repository = repository
        self._doc_writer = doc_writer

    def _call(self, operation: str, function: object, *args: object, **kwargs: object) -> object:
        try:
            return function(*args, **kwargs)
        except GwscliError as error:
            raise translate_drive_error(error, operation) from error

    def _read_markdown(self, path: Path) -> str:
        return path.read_text(encoding="utf-8")

    def replicate_one(
        self,
        local_file: LocalFile,
        project_folder: DriveFile,
        remote_files: dict[str, DriveFile],
        folder_cache: dict[str, str],
    ) -> DriveAction:
        relative = local_file.relative_path
        remote = remote_files.get(relative)
        parent_dir = relative.rsplit("/", 1)[0] if "/" in relative else ""
        try:
            if local_file.kind is FileKind.MARKDOWN:
                return self._replicate_markdown(
                    local_file,
                    remote,
                    project_folder,
                    parent_dir,
                    remote_files,
                    folder_cache,
                )
            if local_file.kind is FileKind.PDF:
                return self._replicate_pdf(
                    local_file,
                    remote,
                    project_folder,
                    parent_dir,
                    remote_files,
                    folder_cache,
                )
        except AuthenticationError:
            raise
        except RemoteStateError:
            raise
        except DocumentRenderError as error:
            return DriveAction(
                relative_path=relative,
                action="failed",
                drive_file_id=remote.file_id if remote is not None else None,
                error_code=error.code,
                error_message=error.message,
            )
        except ExternalToolError as error:
            return DriveAction(
                relative_path=relative,
                action="failed",
                drive_file_id=remote.file_id if remote is not None else None,
                error_code=error.code,
                error_message=error.message,
            )
        except (UnicodeDecodeError, OSError) as error:
            return DriveAction(
                relative_path=relative,
                action="failed",
                drive_file_id=remote.file_id if remote is not None else None,
                error_code="local_read_failed",
                error_message=f"Unable to read {relative} as UTF-8: {error}",
            )
        return DriveAction(
            relative_path=relative,
            action="failed",
            error_code="unsupported_file_type",
            error_message=f"Unsupported file kind for {relative}.",
        )

    def _replicate_markdown(
        self,
        local_file: LocalFile,
        remote: DriveFile | None,
        project_folder: DriveFile,
        parent_dir: str,
        remote_files: dict[str, DriveFile],
        folder_cache: dict[str, str],
    ) -> DriveAction:
        relative = local_file.relative_path
        if remote is not None and remote.mime_type != DOCUMENT_MIME_TYPE:
            return DriveAction(
                relative_path=relative,
                action="failed",
                drive_file_id=remote.file_id,
                error_code="remote_type_conflict",
                error_message=(
                    f"Remote title {relative!r} has MIME type "
                    f"{remote.mime_type!r}, expected {DOCUMENT_MIME_TYPE!r}."
                ),
            )
        markdown_text = self._read_markdown(local_file.absolute_path)
        if remote is None:
            parent_id = self._repository.ensure_folder_path(
                project_folder.file_id, parent_dir, folder_cache
            )
            text = self._doc_writer.prepare_import_text(
                markdown_text, fallback_title=relative
            )
            created = self._call(
                "file creation",
                self._drive.create_text_file,
                relative,
                parent_id=parent_id,
                text=text,
                content_mime_type="text/markdown",
                convert_to_google_type=True,
            )
            assert isinstance(created, DriveFile)
            remote_files[relative] = created
            return DriveAction(
                relative_path=relative,
                action="created",
                drive_file_id=created.file_id,
            )
        self._doc_writer.replace_native_doc(
            remote.file_id, markdown_text, fallback_title=relative
        )
        return DriveAction(
            relative_path=relative,
            action="updated",
            drive_file_id=remote.file_id,
        )

    def _replicate_pdf(
        self,
        local_file: LocalFile,
        remote: DriveFile | None,
        project_folder: DriveFile,
        parent_dir: str,
        remote_files: dict[str, DriveFile],
        folder_cache: dict[str, str],
    ) -> DriveAction:
        relative = local_file.relative_path
        if remote is not None and remote.mime_type != PDF_MIME_TYPE:
            return DriveAction(
                relative_path=relative,
                action="failed",
                drive_file_id=remote.file_id,
                error_code="remote_type_conflict",
                error_message=(
                    f"Remote title {relative!r} has MIME type "
                    f"{remote.mime_type!r}, expected {PDF_MIME_TYPE!r}."
                ),
            )
        if remote is None:
            parent_id = self._repository.ensure_folder_path(
                project_folder.file_id, parent_dir, folder_cache
            )
            created = self._call(
                "binary file creation",
                self._drive.create_binary_file,
                relative,
                parent_id=parent_id,
                source_path=local_file.absolute_path,
                content_mime_type=PDF_MIME_TYPE,
            )
            assert isinstance(created, DriveFile)
            remote_files[relative] = created
            return DriveAction(
                relative_path=relative,
                action="created",
                drive_file_id=created.file_id,
            )
        self._call(
            "binary revision upload",
            self._drive.replace_binary_file,
            remote.file_id,
            source_path=local_file.absolute_path,
            content_mime_type=PDF_MIME_TYPE,
        )
        return DriveAction(
            relative_path=relative,
            action="updated",
            drive_file_id=remote.file_id,
        )

    def prune_orphans(
        self,
        orphans: Sequence[OrphanFile],
        *,
        confirm: bool,
    ) -> list[OrphanFile]:
        results: list[OrphanFile] = []
        for orphan in sorted(orphans, key=lambda item: item.title):
            try:
                self._call(
                    "file trash",
                    self._drive.trash_file,
                    orphan.drive_file_id,
                    confirm=confirm,
                )
            except AuthenticationError:
                raise
            except RemoteStateError:
                raise
            except ExternalToolError as error:
                results.append(
                    OrphanFile(
                        title=orphan.title,
                        drive_file_id=orphan.drive_file_id,
                        mime_type=orphan.mime_type,
                        action="failed",
                        error_message=error.message,
                    )
                )
            else:
                results.append(
                    OrphanFile(
                        title=orphan.title,
                        drive_file_id=orphan.drive_file_id,
                        mime_type=orphan.mime_type,
                        action="trashed",
                    )
                )
        return results
