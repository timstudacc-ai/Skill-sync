"""Offline tests for init, update, and insert operation flows."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from nlm_llm_wiki.commands.init import InitOperation
from nlm_llm_wiki.commands.insert import InsertOperation
from nlm_llm_wiki.commands.update import UpdateOperation
from nlm_llm_wiki.context import create_context
from nlm_llm_wiki.domain.errors import (
    NotebookNotFoundError,
    RemoteStateError,
)
from nlm_llm_wiki.reporting import OperationReport
from nlm_llm_wiki.writing.document_writer import MarkdownDocumentWriter
from tests.fakes import DOC_MIME, FakeDrive, FakeNlm


class StubWriter:
    def __init__(self):
        self._real = MarkdownDocumentWriter()
        self.replace_calls = []

    def prepare_import_text(self, markdown_text, *, fallback_title):
        return self._real.prepare_import_text(
            markdown_text, fallback_title=fallback_title
        )

    def replace_native_doc(self, document_id, markdown_text, *, fallback_title):
        self.replace_calls.append(
            (document_id, markdown_text, fallback_title)
        )


def _make_root(directory: Path) -> Path:
    root = directory / "memory"
    (root / "memory-bank").mkdir(parents=True)
    (root / "artifacts" / "plans").mkdir(parents=True)
    return root


def _context(operation, drive, nlm, writer):
    report = OperationReport(operation, "demo")
    context = create_context(
        report, drive=drive, nlm=nlm, doc_writer=writer
    )
    return report, context


class InitOperationTests(unittest.TestCase):
    def test_fresh_init_creates_remote_layout_sources_and_mapping(self):
        drive = FakeDrive()
        nlm = FakeNlm(drive)
        writer = StubWriter()
        with tempfile.TemporaryDirectory() as directory:
            root = _make_root(Path(directory))
            (root / "memory-bank" / "projectbrief.md").write_text(
                "# Brief\n", encoding="utf-8"
            )
            (root / "artifacts" / "plans" / "plan.pdf").write_bytes(
                b"%PDF-1.4"
            )
            report, context = _context("init", drive, nlm, writer)
            result = InitOperation(context).run(
                root, "demo", override=False
            )
        self.assertIs(result, report)
        self.assertEqual(result.status, "ok")
        self.assertTrue(result.changed)
        payload = result.to_dict()
        self.assertEqual(payload["counts"]["local_files_scanned"], 2)
        self.assertEqual(payload["counts"]["markdown_files"], 1)
        self.assertEqual(payload["counts"]["pdf_files"], 1)
        self.assertEqual(payload["counts"]["drive_files_created"], 2)
        self.assertEqual(payload["counts"]["sources_added"], 2)
        self.assertEqual(payload["counts"]["sources_synced"], 2)
        root_folder_id = payload["remote"]["root_folder_id"]
        project_folder_id = payload["remote"]["project_folder_id"]
        mapping_id = payload["remote"]["mapping_file_id"]
        notebook_id = payload["remote"]["project_notebook_id"]
        self.assertEqual(drive.files[root_folder_id].title, "nlm-llm-wiki")
        self.assertEqual(drive.files[project_folder_id].title, "demo")
        mapping = json.loads(drive.contents[mapping_id])
        self.assertEqual(mapping["project_name"], "demo")
        self.assertEqual(mapping["project_notebook_id"], notebook_id)
        self.assertEqual(mapping["documentation_notebook_ids"], [])
        self.assertEqual(
            nlm.notebooks[notebook_id].title, "[PROJECT]demo"
        )
        titles = {
            source.title
            for source in nlm.sources[notebook_id]
        }
        self.assertEqual(
            titles,
            {
                "memory-bank/projectbrief.md",
                "artifacts/plans/plan.pdf",
            },
        )
        self.assertEqual(payload["notebooks"][0]["role"], "project")

    def test_init_is_idempotent_without_override(self):
        drive = FakeDrive()
        nlm = FakeNlm(drive)
        writer = StubWriter()
        with tempfile.TemporaryDirectory() as directory:
            root = _make_root(Path(directory))
            (root / "memory-bank" / "a.md").write_text(
                "# A\n", encoding="utf-8"
            )
            _, first_context = _context("init", drive, nlm, writer)
            first_report = InitOperation(first_context).run(root, "demo")
            file_count = len(drive.files)
            second_report, second_context = _context(
                "init", drive, nlm, writer
            )
            result = InitOperation(second_context).run(root, "demo")
        self.assertTrue(first_report.changed)
        self.assertFalse(result.changed)
        self.assertEqual(result.status, "ok")
        self.assertEqual(len(drive.files), file_count)
        self.assertEqual(len(nlm.notebooks), 1)
        self.assertEqual(len(nlm.sources), 1)
        self.assertEqual(len(nlm.sources[next(iter(nlm.sources))]), 1)

    def test_partial_layer_requires_override_and_repair_reuses_ids(self):
        drive = FakeDrive()
        nlm = FakeNlm(drive)
        writer = StubWriter()
        with tempfile.TemporaryDirectory() as directory:
            root = _make_root(Path(directory))
            (root / "memory-bank" / "a.md").write_text(
                "# A\n", encoding="utf-8"
            )
            _, first_context = _context("init", drive, nlm, writer)
            first_report = InitOperation(first_context).run(root, "demo")
            first_payload = first_report.to_dict()
            project_folder_id = first_payload["remote"]["project_folder_id"]
            mapping_id = first_payload["remote"]["mapping_file_id"]
            drive.trashed.add(mapping_id)
            _, second_context = _context("init", drive, nlm, writer)
            with self.assertRaises(RemoteStateError) as context:
                InitOperation(second_context).run(root, "demo")
            self.assertEqual(context.exception.code, "layer_partial")
            report, third_context = _context("init", drive, nlm, writer)
            result = InitOperation(third_context).run(
                root, "demo", override=True
            )
        self.assertEqual(result.status, "ok")
        self.assertTrue(result.changed)
        self.assertEqual(
            result.to_dict()["remote"]["project_folder_id"],
            project_folder_id,
        )
        self.assertNotEqual(
            result.to_dict()["remote"]["mapping_file_id"], mapping_id
        )
        self.assertTrue(report.to_dict()["warnings"])
        self.assertEqual(
            len(nlm.notebooks), 1
        )
        notebook_id = result.to_dict()["remote"]["project_notebook_id"]
        self.assertEqual(len(nlm.sources[notebook_id]), 1)

    def test_override_replaces_missing_notebook_and_preserves_docs(self):
        drive = FakeDrive()
        nlm = FakeNlm(drive)
        writer = StubWriter()
        with tempfile.TemporaryDirectory() as directory:
            root = _make_root(Path(directory))
            (root / "memory-bank" / "a.md").write_text(
                "# A\n", encoding="utf-8"
            )
            _, first_context = _context("init", drive, nlm, writer)
            first_report = InitOperation(first_context).run(root, "demo")
            first_payload = first_report.to_dict()
            project_folder_id = first_payload["remote"]["project_folder_id"]
            old_notebook_id = first_payload["remote"]["project_notebook_id"]
            mapping_id = first_payload["remote"]["mapping_file_id"]
            old_mapping = json.loads(drive.contents[mapping_id])
            old_mapping["documentation_notebook_ids"] = ["doc-keep"]
            drive.contents[mapping_id] = json.dumps(old_mapping)
            nlm.notebooks.pop(old_notebook_id)
            report, second_context = _context("init", drive, nlm, writer)
            result = InitOperation(second_context).run(
                root, "demo", override=True
            )
        payload = result.to_dict()
        self.assertEqual(
            payload["remote"]["project_folder_id"], project_folder_id
        )
        new_notebook_id = payload["remote"]["project_notebook_id"]
        self.assertNotEqual(new_notebook_id, old_notebook_id)
        self.assertEqual(
            payload["remote"]["documentation_notebook_ids"], ["doc-keep"]
        )
        self.assertTrue(
            any(old_notebook_id in warning for warning in payload["warnings"])
        )
        new_mapping = json.loads(
            drive.contents[payload["remote"]["mapping_file_id"]]
        )
        self.assertEqual(
            new_mapping["documentation_notebook_ids"], ["doc-keep"]
        )


class UpdateOperationTests(unittest.TestCase):
    def _init(self, root, drive, nlm, writer):
        _, context = _context("init", drive, nlm, writer)
        return InitOperation(context).run(root, "demo").to_dict()

    def test_update_missing_layer_errors(self):
        drive = FakeDrive()
        nlm = FakeNlm(drive)
        writer = StubWriter()
        with tempfile.TemporaryDirectory() as directory:
            root = _make_root(Path(directory))
            _, context = _context("update", drive, nlm, writer)
            with self.assertRaises(RemoteStateError) as raised:
                UpdateOperation(context).run(root, "demo")
        self.assertEqual(raised.exception.code, "layer_missing")

    def test_update_creates_updates_reports_orphans_and_prunes(self):
        drive = FakeDrive()
        nlm = FakeNlm(drive)
        writer = StubWriter()
        with tempfile.TemporaryDirectory() as directory:
            root = _make_root(Path(directory))
            (root / "memory-bank" / "a.md").write_text(
                "# A\n", encoding="utf-8"
            )
            (root / "artifacts" / "plans" / "b.pdf").write_bytes(
                b"%PDF-1.4"
            )
            initial = self._init(root, drive, nlm, writer)
            notebook_id = initial["remote"]["project_notebook_id"]
            b_remote = next(
                item
                for item in drive.files.values()
                if item.title == "artifacts/plans/b.pdf"
            )
            (root / "memory-bank" / "a.md").write_text(
                "# A updated\n", encoding="utf-8"
            )
            (root / "memory-bank" / "c.md").write_text(
                "# C\n", encoding="utf-8"
            )
            (root / "artifacts" / "plans" / "b.pdf").unlink()
            report, context = _context("update", drive, nlm, writer)
            result = UpdateOperation(context).run(
                root, "demo", prune=False
            )
            payload = result.to_dict()
            self.assertTrue(result.changed)
            self.assertEqual(payload["status"], "ok")
            self.assertEqual(payload["counts"]["drive_files_created"], 1)
            self.assertEqual(payload["counts"]["drive_files_updated"], 1)
            self.assertEqual(payload["counts"]["orphans_reported"], 1)
            self.assertEqual(payload["orphans"][0]["action"], "reported")
            self.assertEqual(
                payload["orphans"][0]["title"], "artifacts/plans/b.pdf"
            )
            self.assertNotIn(b_remote.file_id, drive.trashed)
            dangling_titles = {
                item["title"] for item in payload["dangling_sources"]
            }
            self.assertIn("artifacts/plans/b.pdf", dangling_titles)
            report2, context2 = _context("update", drive, nlm, writer)
            result2 = UpdateOperation(context2).run(
                root, "demo", prune=True
            )
            payload2 = result2.to_dict()
        self.assertEqual(payload2["orphans"][0]["action"], "trashed")
        self.assertEqual(payload2["counts"]["orphans_trashed"], 1)
        self.assertIn(b_remote.file_id, drive.trashed)
        source_titles = {
            source.title
            for source in nlm.sources[notebook_id]
        }
        self.assertIn("artifacts/plans/b.pdf", source_titles)

    def test_update_syncs_all_mapped_notebooks_and_reports_missing(self):
        drive = FakeDrive()
        nlm = FakeNlm(drive)
        writer = StubWriter()
        with tempfile.TemporaryDirectory() as directory:
            root = _make_root(Path(directory))
            (root / "memory-bank" / "a.md").write_text(
                "# A\n", encoding="utf-8"
            )
            initial = self._init(root, drive, nlm, writer)
            project_notebook_id = initial["remote"]["project_notebook_id"]
            nlm.add_notebook("doc-1", "Documentation")
            _, insert_context = _context("insert", drive, nlm, writer)
            InsertOperation(insert_context).run(root, "demo", "doc-1")
            report, update_context = _context("update", drive, nlm, writer)
            result = UpdateOperation(update_context).run(root, "demo")
            self.assertFalse(result.has_errors)
            synced_notebooks = {call[0] for call in nlm.sync_calls}
            self.assertEqual(
                synced_notebooks, {project_notebook_id, "doc-1"}
            )
            nlm.notebooks.pop("doc-1")
            report2, update_context2 = _context(
                "update", drive, nlm, writer
            )
            result2 = UpdateOperation(update_context2).run(root, "demo")
        self.assertTrue(result2.has_errors)
        self.assertEqual(result2.status, "partial")
        errors = result2.to_dict()["errors"]
        self.assertIn(
            ("notebook_not_found", "doc-1"),
            {(error["code"], error["notebook_id"]) for error in errors},
        )

    def test_update_unreadable_local_file_is_item_error(self):
        drive = FakeDrive()
        nlm = FakeNlm(drive)
        writer = StubWriter()
        with tempfile.TemporaryDirectory() as directory:
            root = _make_root(Path(directory))
            (root / "memory-bank" / "a.md").write_text(
                "# A\n", encoding="utf-8"
            )
            self._init(root, drive, nlm, writer)
            (root / "memory-bank" / "bad.md").write_bytes(b"\xff\xfe")
            report, context = _context("update", drive, nlm, writer)
            result = UpdateOperation(context).run(root, "demo")
        self.assertTrue(result.has_errors)
        self.assertEqual(result.status, "partial")
        codes = {
            error["code"]
            for error in result.to_dict()["errors"]
        }
        self.assertIn("local_read_failed", codes)
        self.assertFalse(
            any(
                item.title == "memory-bank/bad.md"
                for item in drive.files.values()
            )
        )

    def test_unsupported_local_file_prevents_orphan_of_same_title(self):
        drive = FakeDrive()
        nlm = FakeNlm(drive)
        writer = StubWriter()
        with tempfile.TemporaryDirectory() as directory:
            root = _make_root(Path(directory))
            (root / "memory-bank" / "a.md").write_text(
                "# A\n", encoding="utf-8"
            )
            initial = self._init(root, drive, nlm, writer)
            project_folder_id = initial["remote"]["project_folder_id"]
            memory_folder = drive.find_child(
                project_folder_id,
                "memory-bank",
                mime_type="application/vnd.google-apps.folder",
            )
            drive.add_existing(
                title="memory-bank/notes.txt",
                mime_type=DOC_MIME,
                parent_id=memory_folder.file_id,
            )
            (root / "memory-bank" / "notes.txt").write_text(
                "notes", encoding="utf-8"
            )
            report, context = _context("update", drive, nlm, writer)
            result = UpdateOperation(context).run(
                root, "demo", prune=True
            )
        self.assertEqual(result.to_dict()["orphans"], [])
        self.assertEqual(result.to_dict()["counts"]["orphans_trashed"], 0)


class InsertOperationTests(unittest.TestCase):
    def _init(self, root, drive, nlm, writer):
        _, context = _context("init", drive, nlm, writer)
        return InitOperation(context).run(root, "demo").to_dict()

    def test_insert_maps_sources_and_is_idempotent(self):
        drive = FakeDrive()
        nlm = FakeNlm(drive)
        writer = StubWriter()
        with tempfile.TemporaryDirectory() as directory:
            root = _make_root(Path(directory))
            (root / "memory-bank" / "a.md").write_text(
                "# A\n", encoding="utf-8"
            )
            initial = self._init(root, drive, nlm, writer)
            project_notebook_id = initial["remote"]["project_notebook_id"]
            nlm.add_notebook("doc-1", "Documentation")
            report, context = _context("insert", drive, nlm, writer)
            result = InsertOperation(context).run(root, "demo", "doc-1")
            payload = result.to_dict()
            self.assertTrue(result.changed)
            self.assertFalse(result.has_errors)
            self.assertEqual(
                payload["remote"]["documentation_notebook_ids"], ["doc-1"]
            )
            mapping = json.loads(
                drive.contents[payload["remote"]["mapping_file_id"]]
            )
            self.assertEqual(
                mapping["documentation_notebook_ids"], ["doc-1"]
            )
            doc_titles = {
                source.title for source in nlm.sources["doc-1"]
            }
            self.assertEqual(doc_titles, {"memory-bank/a.md"})
            add_count = len(nlm.add_calls)
            report2, context2 = _context("insert", drive, nlm, writer)
            result2 = InsertOperation(context2).run(
                root, "demo", "doc-1"
            )
            payload2 = result2.to_dict()
            self.assertFalse(result2.changed)
            self.assertEqual(
                payload2["remote"]["documentation_notebook_ids"], ["doc-1"]
            )
            self.assertEqual(len(nlm.add_calls), add_count)
            self.assertEqual(
                {source.title for source in nlm.sources["doc-1"]},
                {"memory-bank/a.md"},
            )
            self.assertEqual(
                len(nlm.sources[project_notebook_id]), 1
            )

    def test_insert_validates_target_and_missing_drive_files(self):
        drive = FakeDrive()
        nlm = FakeNlm(drive)
        writer = StubWriter()
        with tempfile.TemporaryDirectory() as directory:
            root = _make_root(Path(directory))
            (root / "memory-bank" / "a.md").write_text(
                "# A\n", encoding="utf-8"
            )
            initial = self._init(root, drive, nlm, writer)
            project_notebook_id = initial["remote"]["project_notebook_id"]
            nlm.add_notebook("doc-1", "Documentation")
            _, context = _context("insert", drive, nlm, writer)
            with self.assertRaises(RemoteStateError) as raised:
                InsertOperation(context).run(
                    root, "demo", project_notebook_id
                )
            self.assertEqual(
                raised.exception.code, "target_is_project_notebook"
            )
            _, context_missing = _context("insert", drive, nlm, writer)
            with self.assertRaises(NotebookNotFoundError):
                InsertOperation(context_missing).run(
                    root, "demo", "missing-nb"
                )
            (root / "memory-bank" / "new.md").write_text(
                "# New\n", encoding="utf-8"
            )
            report, context_partial = _context("insert", drive, nlm, writer)
            result = InsertOperation(context_partial).run(
                root, "demo", "doc-1"
            )
        self.assertTrue(result.has_errors)
        self.assertEqual(result.status, "partial")
        self.assertEqual(
            [error["code"] for error in result.to_dict()["errors"]],
            ["remote_file_missing"],
        )
        self.assertEqual(
            {source.title for source in nlm.sources["doc-1"]},
            {"memory-bank/a.md"},
        )


if __name__ == "__main__":
    unittest.main()
