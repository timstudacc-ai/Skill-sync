"""Offline tests for domain naming, mapping, models, and local scanning."""

from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from nlm_llm_wiki.domain.errors import LocalInputError, RemoteStateError, UsageError
from nlm_llm_wiki.domain.mapping import (
    MappingDocument,
    parse_mapping,
    serialize_mapping,
)
from nlm_llm_wiki.domain.naming import (
    file_kind_for,
    is_project_memory_title,
    mapping_file_title,
    project_notebook_title,
    relative_path,
    source_type_for,
    validate_project_name,
)
from nlm_llm_wiki.domain.models import FileKind
from nlm_llm_wiki.local.scanner import LocalMemoryScanner


class NamingTests(unittest.TestCase):
    def test_validate_project_name_accepts_valid_name(self):
        self.assertEqual(validate_project_name("hexapod-navigation"), "hexapod-navigation")

    def test_validate_project_name_rejects_bad_names(self):
        bad_names = [
            "",
            "  ",
            " padded",
            "padded ",
            "a" * 201,
            "a/b",
            "a\\b",
            "a\x00b",
            "a\nb",
            ".",
            "..",
        ]
        for name in bad_names:
            with self.subTest(name=name):
                with self.assertRaises(UsageError):
                    validate_project_name(name)

    def test_title_helpers(self):
        self.assertEqual(project_notebook_title("demo"), "[PROJECT]demo")
        self.assertEqual(
            mapping_file_title("demo"), "[PROJECT]demo_mapping.json"
        )

    def test_path_and_kind_helpers(self):
        self.assertEqual(relative_path(Path("/a/b"), Path("/a/b/c/d.md")), "c/d.md")
        self.assertIs(file_kind_for("x.MD"), FileKind.MARKDOWN)
        self.assertIs(file_kind_for("x.Pdf"), FileKind.PDF)
        self.assertIsNone(file_kind_for("x.png"))
        self.assertEqual(source_type_for(FileKind.MARKDOWN), "doc")
        self.assertEqual(source_type_for(FileKind.PDF), "pdf")
        self.assertTrue(is_project_memory_title("memory-bank/a.md"))
        self.assertTrue(is_project_memory_title("artifacts/a.pdf"))
        self.assertFalse(is_project_memory_title("other/a.md"))
        self.assertFalse(is_project_memory_title("memory-bank"))


class MappingTests(unittest.TestCase):
    def test_parse_mapping_deduplicates_and_preserves_order(self):
        text = (
            '{"schema_version": 1, "project_name": "demo", '
            '"project_notebook_id": "nb-1", '
            '"documentation_notebook_ids": ["doc-b", "doc-a", "doc-b"], '
            '"extra": true}'
        )
        parsed = parse_mapping(text, expected_project_name="demo")
        self.assertEqual(parsed.project_notebook_id, "nb-1")
        self.assertEqual(
            parsed.documentation_notebook_ids, ("doc-b", "doc-a")
        )
        self.assertIsNone(parsed.updated_at)

    def test_serialize_mapping_is_deterministic_and_sets_timestamp(self):
        document = MappingDocument(
            schema_version=1,
            project_name="demo",
            project_notebook_id="nb-1",
            documentation_notebook_ids=("doc-z", "doc-a", "doc-z"),
        )
        moment = datetime(2026, 12, 26, 9, 20, 20, tzinfo=timezone.utc)
        text = serialize_mapping(document, now=moment)
        self.assertEqual(
            text,
            '{\n'
            '  "documentation_notebook_ids": [\n'
            '    "doc-a",\n'
            '    "doc-z"\n'
            '  ],\n'
            '  "project_name": "demo",\n'
            '  "project_notebook_id": "nb-1",\n'
            '  "schema_version": 1,\n'
            '  "updated_at": "2026-12-26T09:20:20Z"\n'
            '}\n',
        )

    def test_parse_mapping_validation_errors(self):
        cases = [
            ("not json", "mapping_invalid"),
            ("[]", "mapping_invalid"),
            ('{"schema_version": 2}', "mapping_invalid"),
            (
                '{"schema_version": 1, "project_name": "other", '
                '"project_notebook_id": "nb", '
                '"documentation_notebook_ids": []}',
                "mapping_project_mismatch",
            ),
            (
                '{"schema_version": 1, "project_name": "demo", '
                '"project_notebook_id": "", '
                '"documentation_notebook_ids": []}',
                "mapping_invalid",
            ),
            (
                '{"schema_version": 1, "project_name": "demo", '
                '"project_notebook_id": "nb", '
                '"documentation_notebook_ids": ["ok", ""]}',
                "mapping_invalid",
            ),
        ]
        for text, code in cases:
            with self.subTest(code=code):
                with self.assertRaises(RemoteStateError) as context:
                    parse_mapping(text, expected_project_name="demo")
                self.assertEqual(context.exception.code, code)


class ScannerTests(unittest.TestCase):
    def test_scanner_rejects_missing_root_and_topic_folder(self):
        scanner = LocalMemoryScanner()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "missing"
            with self.assertRaises(LocalInputError) as context:
                scanner.scan(root)
            self.assertEqual(context.exception.code, "local_path_missing")
            root.mkdir()
            with self.assertRaises(LocalInputError) as context:
                scanner.scan(root)
            self.assertEqual(context.exception.code, "topic_folder_missing")

    def test_scanner_walks_deterministically_and_skips(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "memory-bank").mkdir()
            (root / "artifacts" / "plans").mkdir(parents=True)
            (root / "artifacts" / "empty").mkdir()
            (root / "memory-bank" / "projectbrief.md").write_text("# Brief\n", encoding="utf-8")
            (root / "memory-bank" / "notes.txt").write_text("x", encoding="utf-8")
            (root / "artifacts" / "plans" / "plan.pdf").write_bytes(b"%PDF-1.4")
            target = root / "memory-bank" / "link.md"
            target.symlink_to(root / "memory-bank" / "projectbrief.md")
            snapshot = LocalMemoryScanner().scan(root)
            self.assertEqual(
                [item.relative_path for item in snapshot.files],
                ["artifacts/plans/plan.pdf", "memory-bank/projectbrief.md"],
            )
            self.assertEqual(
                snapshot.files[0].kind, FileKind.PDF
            )
            self.assertEqual(
                snapshot.all_local_paths,
                frozenset(
                    {
                        "memory-bank/projectbrief.md",
                        "memory-bank/notes.txt",
                        "artifacts/plans/plan.pdf",
                    }
                ),
            )
            self.assertIn("artifacts/empty", snapshot.directories)
            self.assertIn("memory-bank", snapshot.directories)
            skipped = {
                item.relative_path: item.reason
                for item in snapshot.skipped
            }
            self.assertEqual(skipped["memory-bank/notes.txt"], "unsupported_file_type")
            self.assertEqual(skipped["memory-bank/link.md"], "symlink_not_followed")


if __name__ == "__main__":
    unittest.main()
