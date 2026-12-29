from __future__ import annotations

from collections.abc import Sequence

from ..domain.models import (
    DriveFile,
    ExpectedSource,
    FileKind,
    LocalMemorySnapshot,
    NotebookSource,
)
from ..domain.naming import is_project_memory_title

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
    @staticmethod
    def expected_sources(
        snapshot: LocalMemorySnapshot,
        remote_files: dict[str, DriveFile],
    ) -> dict[str, ExpectedSource]:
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
        identifiers = {
            source.source_id
            for source in existing
            if source.title in expected_titles
        }
        return sorted(identifiers)

    @staticmethod
    def dangling_sources(
        existing: Sequence[NotebookSource],
        expected_titles: set[str],
    ) -> list[NotebookSource]:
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
        conflicts: list[tuple[ExpectedSource, NotebookSource]] = []
        for source in sorted(
            expected.values(), key=lambda item: item.title
        ):
            for existing_source in sorted(
                existing, key=lambda item: item.source_id
            ):
                if existing_source.title != source.title:
                    continue
                if existing_source.source_type != source.source_type:
                    conflicts.append((source, existing_source))
        return conflicts
