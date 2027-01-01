"""Immutable value objects shared across the wrapper layers."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from gwscli_wrapper.drive_ops import DriveFile


class FileKind(Enum):
    """File formats the wrapper replicates to Drive and NotebookLM."""

    MARKDOWN = "markdown"
    PDF = "pdf"


@dataclass(frozen=True)
class SkippedItem:
    """Local entry that was not replicated and the reason it was skipped.

    Note:
        Reason values (`symlink_not_followed`, `unsupported_file_type`,
        `file_unreadable`) are stable report tokens consumed by callers.
    """

    relative_path: str
    reason: str


@dataclass(frozen=True)
class LocalFile:
    """Supported file under the project memory root.

    Note:
        `relative_path` is POSIX-style and becomes both the Drive file title
        and the NotebookLM source title, so it must stay unique and stable.
    """

    relative_path: str
    absolute_path: Path
    kind: FileKind
    size_bytes: int


@dataclass(frozen=True)
class LocalMemorySnapshot:
    """Immutable result of one local project memory scan.

    Attributes:
        files: Supported files only, sorted by relative path.
        directories: All directories under the topic folders, including empty
            ones, because Drive folders mirror the local tree.
        all_local_paths: Every regular file path including unsupported ones.
            Orphan detection uses this set so an unsupported local file still
            protects a remote file with the same title from being treated as
            an orphan.
        skipped: Unsupported or unreadable entries with their reason.
    """

    root: Path
    files: tuple[LocalFile, ...]
    directories: tuple[str, ...]
    all_local_paths: frozenset[str]
    skipped: tuple[SkippedItem, ...]


@dataclass(frozen=True)
class RemoteLayerState:
    """Resolved remote layer members and tree indexes.

    Attributes:
        folders: Relative directory paths mapped to Drive folder IDs.
        files: Drive file titles mapped to remote file metadata; titles act as
            the live matching key because `nlm source list` exposes no Drive
            file ID.
    """

    root_folder: DriveFile | None
    project_folder: DriveFile | None
    mapping_file: DriveFile | None
    folders: dict[str, str]
    files: dict[str, DriveFile]


@dataclass(frozen=True)
class NotebookRef:
    """A NotebookLM notebook identified by ID, with its display metadata."""

    notebook_id: str
    title: str
    source_count: int
    url: str = ""


@dataclass(frozen=True)
class NotebookSource:
    """A live Drive-backed source as listed by NotebookLM.

    Note:
        The listing provides title and type but not the Drive file ID, which
        is why source matching compares titles.
    """

    source_id: str
    title: str
    source_type: str


@dataclass(frozen=True)
class SourceAddOutcome:
    """The source created by one `nlm source add` call."""

    source_id: str
    title: str
    source_type: str


@dataclass(frozen=True)
class SyncReport:
    """Requested versus reported sync counts from one sync operation.

    The reported count is parsed from CLI output because a zero exit code
    does not prove sources were synced.
    """

    requested_count: int
    reported_synced_count: int
    message: str


@dataclass(frozen=True)
class ExpectedSource:
    """A project-memory Drive source that should exist in mapped notebooks.

    Note:
        `title` is the relative path and the comparison key. `source_type`
        uses the listing vocabulary (`google_docs` or `pdf`), not the
        `doc`/`pdf` token passed to `nlm source add --type`. `is_stale`
        marks sources whose local content changed or that a run forces.
    """

    title: str
    drive_file_id: str
    source_type: str
    is_stale: bool = False


@dataclass(frozen=True)
class OrphanFile:
    """Remote file with no matching local path and the action taken on it.

    `action` is `reported`, `trashed`, or `failed`; failed entries carry
    `error_message` for the item error recorded in the report.
    """

    title: str
    drive_file_id: str
    mime_type: str
    action: str
    error_message: str = ""


@dataclass(frozen=True)
class DanglingSource:
    """NotebookLM source in the project-memory namespace with no local file.

    Reported so the user can remove it manually in the NotebookLM GUI; the
    wrapper never deletes sources.
    """

    notebook_id: str
    source_id: str
    title: str


__all__ = [
    "DanglingSource",
    "DriveFile",
    "ExpectedSource",
    "FileKind",
    "LocalFile",
    "LocalMemorySnapshot",
    "NotebookRef",
    "NotebookSource",
    "OrphanFile",
    "RemoteLayerState",
    "SkippedItem",
    "SourceAddOutcome",
    "SyncReport",
]
