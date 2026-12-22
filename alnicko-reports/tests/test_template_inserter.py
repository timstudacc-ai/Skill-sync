"""Offline tests for exact-name template copying."""

import unittest
from unittest.mock import Mock, patch

from gwscli_wrapper.drive_ops import CopiedDocument

from alnicko_reports import (
    AlnickoReportError,
    TemplateInserter,
    TemplateMap,
)


class TemplateInserterTests(unittest.TestCase):
    def setUp(self):
        self.template_map = TemplateMap(
            {"Exact Template": "template-file-id"}
        )
        self.copier = Mock()
        self.copier.copy_file.return_value = CopiedDocument(
            document_id="copied-id",
            title="New report",
            view_url="https://example.test/copied",
            parent_id="folder-id",
        )
        self.inserter = TemplateInserter(self.template_map, self.copier)

    def test_construction_does_not_copy(self):
        self.copier.copy_file.assert_not_called()

    def test_insert_resolves_exact_name_and_passes_parent(self):
        copied = self.inserter.insert(
            "Exact Template",
            "New report",
            "folder-id",
        )
        self.copier.copy_file.assert_called_once_with(
            "template-file-id",
            "New report",
            parent_id="folder-id",
        )
        self.assertEqual(copied.document_id, "copied-id")
        self.assertEqual(copied.parent_id, "folder-id")

    def test_unknown_name_does_not_copy(self):
        with self.assertRaises(AlnickoReportError):
            self.inserter.insert(
                "exact template",
                "New report",
                "folder-id",
            )
        self.copier.copy_file.assert_not_called()

    def test_requires_title_and_parent(self):
        for title, parent_id in (
            ("", "folder-id"),
            (" ", "folder-id"),
            ("New report", ""),
            ("New report", " "),
            (None, "folder-id"),
            ("New report", None),
        ):
            with self.subTest(title=title, parent_id=parent_id):
                with self.assertRaises(AlnickoReportError):
                    self.inserter.insert(
                        "Exact Template",
                        title,
                        parent_id,
                    )
        self.copier.copy_file.assert_not_called()

    def test_rejects_wrong_template_map_type(self):
        with self.assertRaises(AlnickoReportError):
            TemplateInserter("not a map", self.copier)

    def test_default_copier_uses_timeout_and_executable(self):
        with patch(
            "alnicko_reports.template_inserter.DocumentCopier"
        ) as copier_class:
            copier_class.return_value = self.copier
            TemplateInserter(
                self.template_map,
                timeout=45,
                executable="/bin/gwscli",
            )
        copier_class.assert_called_once_with(
            timeout=45,
            executable="/bin/gwscli",
        )
        self.copier.copy_file.assert_not_called()


if __name__ == "__main__":
    unittest.main()
