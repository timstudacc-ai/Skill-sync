"""Comparisons between expected files and live NotebookLM sources.

The pure title-based helpers are rebuilt from live data on each run because the
wrapper persists no source mapping; source titles are the only available
matching key. Instance methods own local content-hash state and staleness
decisions for a project root.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path

from ..domain.models import (
    DriveFile,
    ExpectedSource,
    FileKind,
    LocalFile,
    LocalMemorySnapshot,
    NotebookSource,
)
from ..domain.naming import is_project_memory_title
from ..local.hash_map import HashStore, sha256_file

DOCUMENT_MIME_TYPE = "application/vnd.google-apps.document"
PDF_MIME_TYPE = "application/pdf"


def _expected_mime(kind: FileKind) -> str:
    if kind is FileKind.MARKDOWN:
        return DOCUMENT_MIME_TYPE
    return PDF_MIME_TYPE


def _expected_source_type(kind: FileKind) -> str:
    if kind is FileKind.MARKDOWN:
        return "google_docs"
    return "pdf"


class SourceRegistry:
    """Title-based source helpers plus per-project content-hash staleness state."""

    def __init__(self, hash_map_path: Path, project_name: str) -> None:
        self._store = HashStore(hash_map_path, project_name)
        self._hashes: dict[str, str] | None = None
        self._warnings: list[str] = []

    @property
    def hash_map_path(self) -> Path:
        return self._store.path

    @property
    def warnings(self) -> tuple[str, ...]:
        """Return warnings raised while loading the local hash state."""
        self._ensure_loaded()
        return tuple(self._warnings)

    def _ensure_loaded(self) -> dict[str, str]:
        if self._hashes is None:
            files, warning = self._store.load()
            self._hashes = files
            if warning is not None:
                self._warnings.append(warning)
        return self._hashes

    @staticmethod
    def _current_hash(local_file: LocalFile) -> str | None:
        try:
            return sha256_file(local_file.absolute_path)
        except OSError:
            return None

    def paths_needing_upload(
        self,
        snapshot: LocalMemorySnapshot,
        remote_files: dict[str, DriveFile],
        *,
        force: bool = False,
    ) -> set[str]:
        """Return supported local paths that need a Drive create or update.

        A path is uploaded when `force` is true, no stored hash exists, the
        local SHA-256 differs from the stored value, the Drive file is missing,
        or the Drive file has the wrong MIME type.
        """
        hashes = self._ensure_loaded()
        needing: set[str] = set()
        for local_file in snapshot.files:
            path = local_file.relative_path
            if force:
                needing.add(path)
                continue
            remote = remote_files.get(path)
            if (
                remote is None
                or remote.mime_type != _expected_mime(local_file.kind)
            ):
                needing.add(path)
                continue
            stored = hashes.get(path)
            if stored is None:
                needing.add(path)
                continue
            current = self._current_hash(local_file)
            if current is None or current != stored:
                needing.add(path)
        return needing

    def compute_stale_sources(
        self,
        expected: dict[str, ExpectedSource],
        snapshot: LocalMemorySnapshot,
        *,
        force: bool = False,
        only_paths: set[str] | None = None,
    ) -> dict[str, ExpectedSource]:
        """Return expected sources with `is_stale` set from local hash state.

        A source is stale when `force` is true or its current hash is missing
        from the stored map or differs from it. When `only_paths` is supplied,
        paths outside it stay non-stale so failed Drive replications do not
        mark sources stale.
        """
        hashes = self._ensure_loaded()
        files_by_path = {
            item.relative_path: item for item in snapshot.files
        }
        updated: dict[str, ExpectedSource] = {}
        for path, source in expected.items():
            if only_paths is not None and path not in only_paths:
                stale = False
            elif force:
                stale = True
            else:
                local_file = files_by_path.get(path)
                current = (
                    self._current_hash(local_file)
                    if local_file is not None
                    else None
                )
                stale = current is None or hashes.get(path) != current
            updated[path] = replace(source, is_stale=stale)
        return updated

    def pending_hashes(
        self,
        snapshot: LocalMemorySnapshot,
        paths: set[str],
    ) -> dict[str, str]:
        """Return SHA-256 hashes for successfully written paths only."""
        wanted = set(paths)
        pending: dict[str, str] = {}
        for local_file in snapshot.files:
            if local_file.relative_path not in wanted:
                continue
            current = self._current_hash(local_file)
            if current is not None:
                pending[local_file.relative_path] = current
        return pending

    def commit_hashes(self, pending: Mapping[str, str]) -> None:
        """Merge pending hashes into the stored map and write it atomically."""
        if not pending:
            return
        hashes = dict(self._ensure_loaded())
        hashes.update(pending)
        self._store.save(hashes)
        self._hashes = hashes

    @staticmethod
    def expected_sources(
        snapshot: LocalMemorySnapshot,
        remote_files: dict[str, DriveFile],
    ) -> dict[str, ExpectedSource]:
        """Build the expected source set for a sync run.

        Args:
            snapshot: Local scan result.
            remote_files: Remote Drive titles with their metadata.

        Returns:
            Expected sources keyed by relative path/title. Supported local
            files missing from Drive or with a conflicting MIME type are
            omitted because they cannot be registered as a valid source.

        Note:
            `source_type` uses the source-list vocabulary (`google_docs` for
            Markdown, `pdf` for PDFs) because `title_conflicts` compares it
            against live listing values, which differ from the `doc` token
            passed to `nlm source add --type`.
        """
        expected: dict[str, ExpectedSource] = {}
        for local_file in snapshot.files:
            remote = remote_files.get(local_file.relative_path)
            if remote is None:
                continue
            if remote.mime_type != _expected_mime(local_file.kind):
                continue
            expected[local_file.relative_path] = ExpectedSource(
                title=local_file.relative_path,
                drive_file_id=remote.file_id,
                source_type=_expected_source_type(local_file.kind),
            )
        return expected

    @staticmethod
    def find_missing(
        expected: dict[str, ExpectedSource],
        existing: Sequence[NotebookSource],
    ) -> list[ExpectedSource]:
        """Return expected sources whose title is absent from the notebook.

        Matching is title-only because the source listing exposes no Drive
        file ID; a same-title source with a different type counts as present
        here so it is never added a second time.
        """
        existing_titles = {source.title for source in existing}
        return sorted(
            (
                source
                for source in expected.values()
                if source.title not in existing_titles
            ),
            key=lambda item: item.title,
        )

    @staticmethod
    def project_source_ids(
        existing: Sequence[NotebookSource],
        expected_titles: set[str],
    ) -> list[str]:
        """Return sorted unique source IDs for titles in the expected set.

        These IDs feed `nlm source sync --source-ids`; deduplication matters
        because a notebook can hold duplicate-title sources.
        """
        identifiers = {
            source.source_id for source in existing if source.title in expected_titles
        }
        return sorted(identifiers)

    @staticmethod
    def dangling_sources(
        existing: Sequence[NotebookSource],
        expected_titles: set[str],
    ) -> list[NotebookSource]:
        """Return live project-memory sources that no local file expects.

        Sources outside the `memory-bank/` or `artifacts/` namespace are not
        wrapper-managed and are ignored. Dangling sources are reported for
        manual removal in the NotebookLM GUI because the wrapper never calls
        `nlm source delete`.
        """
        dangling = [
            source
            for source in existing
            if is_project_memory_title(source.title)
            and source.title not in expected_titles
        ]
        return sorted(dangling, key=lambda item: (item.title, item.source_id))

    @staticmethod
    def title_conflicts(
        expected: dict[str, ExpectedSource],
        existing: Sequence[NotebookSource],
    ) -> list[tuple[ExpectedSource, NotebookSource]]:
        """Return expected/live pairs sharing a title but differing in type.

        A type mismatch is recorded instead of adding the source again because
        adding the same Drive document twice creates a duplicate source.
        """
        conflicts: list[tuple[ExpectedSource, NotebookSource]] = []
        for source in sorted(expected.values(), key=lambda item: item.title):
            for existing_source in sorted(existing, key=lambda item: item.source_id):
                if existing_source.title != source.title:
                    continue
                if existing_source.source_type != source.source_type:
                    conflicts.append((source, existing_source))
        return conflicts
