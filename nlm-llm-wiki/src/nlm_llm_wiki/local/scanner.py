"""Scan a local project memory root into an immutable snapshot.

The scanner owns validation of the root and the two topic folders and reads
only filesystem metadata; file contents are read later during replication.
"""

from __future__ import annotations

from pathlib import Path

from ..domain.errors import LocalInputError
from ..domain.models import LocalFile, LocalMemorySnapshot, SkippedItem
from ..domain.naming import (
    ARTIFACTS_DIR,
    MEMORY_BANK_DIR,
    file_kind_for,
    relative_path,
)


class LocalMemoryScanner:
    """Validate a project memory root and index its files and folders."""

    def scan(self, root: Path) -> LocalMemorySnapshot:
        """Build the snapshot used for Drive replication and orphan detection.

        Args:
            root: Project memory root; must contain real `memory-bank/` and
                `artifacts/` directories.

        Returns:
            Snapshot with supported files, directories, every local file path,
            and skipped entries, all sorted deterministically.

        Raises:
            LocalInputError: When the root is missing, is not a directory, or
                either topic folder is missing, not a directory, or a symlink.

        Note:
            Symlinks are recorded as skipped rather than followed, keeping
            replication confined to the validated root. Keeping only metadata
            here means an unreadable or non-UTF-8 file fails as one item error
            during replication instead of aborting the whole scan.
        """
        root_path = Path(root).expanduser()
        if not root_path.exists():
            raise LocalInputError(
                f"Local project memory root does not exist: {root_path}.",
                code="local_path_missing",
                details={"path": str(root_path)},
            )
        if not root_path.is_dir():
            raise LocalInputError(
                f"Local project memory root is not a directory: {root_path}.",
                code="local_path_not_directory",
                details={"path": str(root_path)},
            )
        root_path = root_path.resolve()
        topic_folders: list[Path] = []
        for name in (MEMORY_BANK_DIR, ARTIFACTS_DIR):
            folder = root_path / name
            if (
                not folder.exists()
                or not folder.is_dir()
                or folder.is_symlink()
            ):
                raise LocalInputError(
                    f"Local project memory requires a {name}/ directory.",
                    code="topic_folder_missing",
                    details={"path": str(folder)},
                )
            topic_folders.append(folder)

        files: list[LocalFile] = []
        directories: list[str] = []
        all_paths: set[str] = set()
        skipped: list[SkippedItem] = []

        def walk(folder: Path) -> None:
            directories.append(relative_path(root_path, folder))
            for entry in sorted(folder.iterdir(), key=lambda item: item.name):
                rel = relative_path(root_path, entry)
                try:
                    is_symlink = entry.is_symlink()
                except OSError:
                    skipped.append(SkippedItem(rel, "file_unreadable"))
                    continue
                if is_symlink:
                    skipped.append(SkippedItem(rel, "symlink_not_followed"))
                    continue
                if entry.is_dir():
                    walk(entry)
                    continue
                if not entry.is_file():
                    skipped.append(SkippedItem(rel, "unsupported_file_type"))
                    continue
                # Recorded before the kind check so an unsupported local file
                # still protects a remote file with the same title from being
                # reported as an orphan.
                all_paths.add(rel)
                kind = file_kind_for(entry)
                if kind is None:
                    skipped.append(SkippedItem(rel, "unsupported_file_type"))
                    continue
                try:
                    size = entry.stat().st_size
                except OSError:
                    skipped.append(SkippedItem(rel, "file_unreadable"))
                    continue
                files.append(
                    LocalFile(
                        relative_path=rel,
                        absolute_path=entry,
                        kind=kind,
                        size_bytes=size,
                    )
                )

        for topic_folder in topic_folders:
            walk(topic_folder)

        files.sort(key=lambda item: item.relative_path)
        directories.sort()
        skipped.sort(key=lambda item: (item.relative_path, item.reason))
        return LocalMemorySnapshot(
            root=root_path,
            files=tuple(files),
            directories=tuple(directories),
            all_local_paths=frozenset(all_paths),
            skipped=tuple(skipped),
        )
