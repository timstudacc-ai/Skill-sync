from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from gwscli_wrapper.drive_ops import DriveFile


class FileKind(Enum):
    MARKDOWN = "markdown"
    PDF = "pdf"


@dataclass(frozen=True)
class SkippedItem:
    relative_path: str
    reason: str


@dataclass(frozen=True)
class LocalFile:
    relative_path: str
    absolute_path: Path
    kind: FileKind
    size_bytes: int


@dataclass(frozen=True)
class LocalMemorySnapshot:
    root: Path
    files: tuple[LocalFile, ...]
    directories: tuple[str, ...]
    all_local_paths: frozenset[str]
    skipped: tuple[SkippedItem, ...]


@dataclass(frozen=True)
class RemoteLayerState:
    root_folder: DriveFile | None
    project_folder: DriveFile | None
    mapping_file: DriveFile | None
    folders: dict[str, str]
    files: dict[str, DriveFile]


@dataclass(frozen=True)
class NotebookRef:
    notebook_id: str
    title: str
    source_count: int
    url: str = ""


@dataclass(frozen=True)
class NotebookSource:
    source_id: str
    title: str
    source_type: str


@dataclass(frozen=True)
class SourceAddOutcome:
    source_id: str
    title: str
    source_type: str


@dataclass(frozen=True)
class SyncReport:
    requested_count: int
    reported_synced_count: int
    message: str


@dataclass(frozen=True)
class ExpectedSource:
    title: str
    drive_file_id: str
    source_type: str


@dataclass(frozen=True)
class OrphanFile:
    title: str
    drive_file_id: str
    mime_type: str
    action: str
    error_message: str = ""


@dataclass(frozen=True)
class DanglingSource:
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
