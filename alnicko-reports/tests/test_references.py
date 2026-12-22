"""Offline coverage tests for bundled report structure references."""

import json
import unittest
from pathlib import Path

from alnicko_reports import TemplateMap

REFERENCES = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "alnicko_reports"
    / "references"
)
STRUCTURES = REFERENCES / "structures"
DEFERRED_TYPES = {
    "backlog",
    "blank_form",
    "blank_template",
    "fw_sw_workbook",
    "generic_template",
    "meeting_notes",
    "terms_of_reference",
    "work_plan",
}
EXPECTED_STRUCTURE_FILES = {
    "standard_report_en.md",
    "standard_report_uk.md",
    "design_input_requirements.md",
    "tech_task.md",
    "test_plan.md",
    "test_report.md",
    "client_summary.md",
    "speck_design_report.md",
    "is_report.md",
    "legacy_report.md",
}


class ReferenceCoverageTests(unittest.TestCase):
    def setUp(self):
        self.structures = json.loads(
            (REFERENCES / "template-structures.json").read_text(
                encoding="utf-8"
            )
        )["templates"]
        self.index_text = (STRUCTURES / "index.md").read_text(
            encoding="utf-8"
        )

    def test_expected_structure_files_exist(self):
        actual = {path.name for path in STRUCTURES.glob("*.md")}
        self.assertTrue(EXPECTED_STRUCTURE_FILES.issubset(actual))
        self.assertTrue((STRUCTURES / "index.md").is_file())

    def test_every_report_like_template_is_indexed_to_existing_file(self):
        report_like = {
            name: data
            for name, data in self.structures.items()
            if data.get("document_type") not in DEFERRED_TYPES
        }
        self.assertEqual(len(report_like), 55)
        map_names = set(TemplateMap.default().names())
        self.assertTrue(set(report_like).issubset(map_names))
        for name in sorted(report_like):
            row_prefix = f"| `{name}` | `"
            matching_lines = [
                line
                for line in self.index_text.splitlines()
                if line.startswith(row_prefix)
            ]
            with self.subTest(template=name):
                self.assertEqual(len(matching_lines), 1)
                remainder = matching_lines[0][len(row_prefix):]
                filename = remainder.split("`", 1)[0]
                self.assertTrue(filename in EXPECTED_STRUCTURE_FILES)
                path = STRUCTURES / filename
                self.assertTrue(path.is_file())
                self.assertIn(
                    f"`{name}`",
                    path.read_text(encoding="utf-8"),
                )

    def test_no_deferred_template_is_mapped_in_index(self):
        deferred = set(self.structures) - {
            name
            for name, data in self.structures.items()
            if data.get("document_type") not in DEFERRED_TYPES
        }
        self.assertEqual(len(deferred), 23)
        for name in deferred:
            with self.subTest(template=name):
                self.assertNotIn(f"| `{name}` |", self.index_text)


if __name__ == "__main__":
    unittest.main()
