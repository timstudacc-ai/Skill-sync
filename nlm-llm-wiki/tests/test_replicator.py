"""Offline tests for Drive file replication and orphan pruning."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from nlm_llm_wiki.domain.models import DriveFile, FileKind, LocalFile, OrphanFile
from nlm_llm_wiki.remote.replicator import DriveReplicator
from nlm_llm_wiki.remote.repository import LayerRepository
from nlm_llm_wiki.writing.document_writer import MarkdownDocumentWriter
from tests.fakes import DOC_MIME, FOLDER_MIME, PDF_MIME, FakeDrive


def _local_file(path: Path, relative: str, kind: FileKind) -> LocalFile:
    return LocalFile(
        relative_path=relative,
        absolute_path=path,
        kind=kind,
        size_bytes=path.stat().st_size,
    )


class ReplicatorTests(unittest.TestCase):
    def _setup(self):
        drive = FakeDrive()
        project = drive.add_existing(
            title="demo",
            mime_type=FOLDER_MIME,
            parent_id="root",
            file_id="project-id",
        )
        repository = LayerRepository(drive)
        writer = MarkdownDocumentWriter()
        replicator = DriveReplicator(drive, repository, writer)
        return drive, project, repository, writer, replicator

    def test_creates_markdown_with_parent_folders(self):
        drive, project, _repo, _writer, replicator = self._setup()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "a.md"
            path.write_text("Body text", encoding="utf-8")
            local = _local_file(path, "memory-bank/a.md", FileKind.MARKDOWN)
            remote_files: dict[str, DriveFile] = {}
            cache: dict[str, str] = {}
            action = replicator.replicate_one(
                local, project, remote_files, cache
            )
        self.assertEqual(action.action, "created")
        created = remote_files["memory-bank/a.md"]
        self.assertEqual(created.mime_type, DOC_MIME)
        self.assertEqual(created.title, "memory-bank/a.md")
        self.assertEqual(cache["memory-bank"], drive.find_child(
            project.file_id, "memory-bank", mime_type=FOLDER_MIME
        ).file_id)
        self.assertEqual(
            drive.contents[created.file_id],
            "# memory-bank/a.md\n\nBody text",
        )

    def test_updates_markdown_in_place(self):
        drive, project, _repo, writer, replicator = self._setup()
        remote = DriveFile(
            "doc-1", "memory-bank/a.md", DOC_MIME, parent_id="folder"
        )
        remote_files = {"memory-bank/a.md": remote}
        writer.replace_native_doc = Mock()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "a.md"
            path.write_text("# New", encoding="utf-8")
            local = _local_file(path, "memory-bank/a.md", FileKind.MARKDOWN)
            action = replicator.replicate_one(
                local, project, remote_files, {}
            )
        self.assertEqual(action.action, "updated")
        self.assertEqual(action.drive_file_id, "doc-1")
        writer.replace_native_doc.assert_called_once_with(
            "doc-1", "# New", fallback_title="memory-bank/a.md"
        )

    def test_markdown_type_conflict_and_unreadable_file(self):
        drive, project, _repo, _writer, replicator = self._setup()
        remote_files = {
            "memory-bank/a.md": DriveFile(
                "pdf-1", "memory-bank/a.md", PDF_MIME
            )
        }
        with tempfile.TemporaryDirectory() as directory:
            good = Path(directory) / "a.md"
            good.write_text("# A", encoding="utf-8")
            action = replicator.replicate_one(
                _local_file(good, "memory-bank/a.md", FileKind.MARKDOWN),
                project,
                remote_files,
                {},
            )
            self.assertEqual(action.error_code, "remote_type_conflict")
            bad = Path(directory) / "bad.md"
            bad.write_bytes(b"\xff\xfe")
            action_bad = replicator.replicate_one(
                _local_file(bad, "memory-bank/bad.md", FileKind.MARKDOWN),
                project,
                {},
                {},
            )
        self.assertEqual(action_bad.action, "failed")
        self.assertEqual(action_bad.error_code, "local_read_failed")

    def test_creates_and_updates_pdf(self):
        drive, project, _repo, _writer, replicator = self._setup()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "b.pdf"
            path.write_bytes(b"%PDF-1.4")
            local = _local_file(
                path, "artifacts/plans/b.pdf", FileKind.PDF
            )
            remote_files: dict[str, DriveFile] = {}
            created = replicator.replicate_one(
                local, project, remote_files, {}
            )
            self.assertEqual(created.action, "created")
            self.assertEqual(
                remote_files["artifacts/plans/b.pdf"].mime_type, PDF_MIME
            )
            updated = replicator.replicate_one(
                local, project, remote_files, {}
            )
        self.assertEqual(created.action, "created")
        self.assertEqual(updated.action, "updated")
        self.assertEqual(updated.drive_file_id, created.drive_file_id)
        self.assertEqual(len(drive.binary_uploads), 2)

    def test_prune_orphans_trashes_when_confirmed(self):
        drive, _project, _repo, _writer, replicator = self._setup()
        orphan_file = drive.add_existing(
            title="artifacts/old.md",
            mime_type=DOC_MIME,
            parent_id="project-id",
            file_id="old-id",
        )
        orphans = [
            OrphanFile(
                title=orphan_file.title,
                drive_file_id=orphan_file.file_id,
                mime_type=orphan_file.mime_type,
                action="reported",
            )
        ]
        results = replicator.prune_orphans(orphans, confirm=True)
        self.assertEqual(results[0].action, "trashed")
        self.assertIn("old-id", drive.trashed)


if __name__ == "__main__":
    unittest.main()
