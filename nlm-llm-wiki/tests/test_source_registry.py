"""Offline tests for expected source, conflict, and dangling source logic."""

from __future__ import annotations

import unittest
from pathlib import Path

from nlm_llm_wiki.domain.models import (
    DriveFile,
    ExpectedSource,
    FileKind,
    LocalFile,
    LocalMemorySnapshot,
    NotebookSource,
)
from nlm_llm_wiki.notebooks.source_registry import SourceRegistry
from tests.fakes import DOC_MIME, PDF_MIME


class SourceRegistryTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = LocalMemorySnapshot(
            root=Path("/tmp/root"),
            files=(
                LocalFile(
                    relative_path="memory-bank/a.md",
                    absolute_path=Path("/tmp/root/memory-bank/a.md"),
                    kind=FileKind.MARKDOWN,
                    size_bytes=1,
                ),
                LocalFile(
                    relative_path="artifacts/b.pdf",
                    absolute_path=Path("/tmp/root/artifacts/b.pdf"),
                    kind=FileKind.PDF,
                    size_bytes=1,
                ),
            ),
            directories=("memory-bank", "artifacts"),
            all_local_paths=frozenset(
                {"memory-bank/a.md", "artifacts/b.pdf"}
            ),
            skipped=(),
        )
        self.remote_files = {
            "memory-bank/a.md": DriveFile("d1", "memory-bank/a.md", DOC_MIME),
            "artifacts/b.pdf": DriveFile("d2", "artifacts/b.pdf", PDF_MIME),
            "artifacts/wrong.md": DriveFile(
                "d3", "artifacts/wrong.md", PDF_MIME
            ),
        }

    def test_expected_sources_requires_expected_mime(self):
        expected = SourceRegistry.expected_sources(
            self.snapshot, self.remote_files
        )
        self.assertEqual(
            expected,
            {
                "memory-bank/a.md": ExpectedSource(
                    "memory-bank/a.md", "d1", "google_docs"
                ),
                "artifacts/b.pdf": ExpectedSource(
                    "artifacts/b.pdf", "d2", "pdf"
                ),
            },
        )

    def test_find_missing_conflicts_ids_and_dangling(self):
        expected = SourceRegistry.expected_sources(
            self.snapshot, self.remote_files
        )
        existing = [
            NotebookSource("s1", "memory-bank/a.md", "pdf"),
            NotebookSource("s2", "memory-bank/a.md", "google_docs"),
            NotebookSource("s3", "artifacts/old.md", "google_docs"),
            NotebookSource("s4", "unrelated/page", "web"),
        ]
        missing = SourceRegistry.find_missing(expected, existing)
        self.assertEqual([item.title for item in missing], ["artifacts/b.pdf"])
        conflicts = SourceRegistry.title_conflicts(expected, existing)
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0][0].title, "memory-bank/a.md")
        self.assertEqual(conflicts[0][1].source_id, "s1")
        ids = SourceRegistry.project_source_ids(
            existing, set(expected)
        )
        self.assertEqual(ids, ["s1", "s2"])
        dangling = SourceRegistry.dangling_sources(
            existing, set(expected)
        )
        self.assertEqual(
            [(item.source_id, item.title) for item in dangling],
            [("s3", "artifacts/old.md")],
        )


if __name__ == "__main__":
    unittest.main()
