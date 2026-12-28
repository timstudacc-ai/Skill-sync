import json
import subprocess
import unittest
from unittest.mock import patch

from gwscli_wrapper import GwscliError, parse_spreadsheet, read_spreadsheet
from gwscli_wrapper.__main__ import main


def values_response():
    return {
        "range": "Weather!A1:C3",
        "values": [
            ["Timestamp", "Reading|type", "Note"],
            ["2026-10-23", 21.5, "line one\nline two"],
            ["2026-10-24", True],
        ],
    }


def spreadsheet_response():
    return {
        "content": {
            "properties": {"title": "Station results"},
            "sheets": [
                {
                    "properties": {"title": "Weather"},
                    "data": [
                        {
                            "rowData": [
                                {
                                    "values": [
                                        {"formattedValue": "Date"},
                                        {"formattedValue": "Temperature"},
                                    ]
                                },
                                {
                                    "values": [
                                        {"formattedValue": "Oct 23"},
                                        {"effectiveValue": {"numberValue": 21.5}},
                                    ]
                                },
                                {
                                    "values": [
                                        {"userEnteredValue": {"stringValue": "Note"}},
                                        {"userEnteredValue": {"formulaValue": "=A1"}},
                                    ]
                                },
                            ]
                        }
                    ],
                },
                {"properties": {"title": "Empty tab"}, "data": []},
            ],
        }
    }


class ParseSpreadsheetTests(unittest.TestCase):
    def test_renders_values_response_and_normalizes_cells(self):
        markdown = parse_spreadsheet(values_response())

        self.assertIn("# Weather!A1:C3", markdown)
        self.assertIn("| Timestamp | Reading\\|type | Note |", markdown)
        self.assertIn("| 2026-10-23 | 21.5 | line one<br>line two |", markdown)
        self.assertIn("| 2026-10-24 | True |  |", markdown)

    def test_renders_full_grid_tabs_and_value_fallbacks(self):
        markdown = parse_spreadsheet(spreadsheet_response())

        self.assertIn("# Station results", markdown)
        self.assertIn("## Weather", markdown)
        self.assertIn("| Oct 23 | 21.5 |", markdown)
        self.assertIn("| Note | =A1 |", markdown)
        self.assertIn("## Empty tab", markdown)
        self.assertNotIn("effectiveFormat", markdown)

    def test_rejects_unsupported_response_shapes(self):
        with self.assertRaisesRegex(GwscliError, "expected 'range' and 'values'"):
            parse_spreadsheet({"content": {"title": "No sheets"}})

    def test_rejects_invalid_values_shape(self):
        with self.assertRaisesRegex(GwscliError, "'values' must be a list of rows"):
            parse_spreadsheet({"range": "A1", "values": "not rows"})

    def test_requires_range_in_values_response(self):
        with self.assertRaisesRegex(GwscliError, "missing 'range'"):
            parse_spreadsheet({"values": [["cell"]]})

    def test_rejects_malformed_spreadsheet_properties(self):
        with self.assertRaisesRegex(GwscliError, "malformed spreadsheet properties"):
            parse_spreadsheet({"content": {"properties": "invalid", "sheets": []}})


class ReadSpreadsheetTests(unittest.TestCase):
    @patch("gwscli_wrapper.reading_docs.common.shutil.which", return_value="/usr/bin/gwscli")
    @patch("gwscli_wrapper.reading_docs.common.subprocess.run")
    def test_range_read_uses_argument_array(self, run, which):
        run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout=json.dumps(values_response()), stderr=""
        )

        markdown = read_spreadsheet("sheet id", "Weather!A1:C3")

        self.assertIn("Weather!A1:C3", markdown)
        self.assertEqual(
            run.call_args.args[0],
            [
                "/usr/bin/gwscli",
                "sheets",
                "get_values",
                "--spreadsheetId",
                "sheet id",
                "--range",
                "Weather!A1:C3",
            ],
        )
        self.assertFalse(run.call_args.kwargs["shell"])
        self.assertNotIn("input", run.call_args.kwargs)
        which.assert_called_once_with("gwscli")

    @patch("gwscli_wrapper.reading_docs.common.shutil.which", return_value="gwscli")
    @patch("gwscli_wrapper.reading_docs.common.subprocess.run")
    def test_unranged_read_requests_full_grid(self, run, which):
        run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout=json.dumps(spreadsheet_response()), stderr=""
        )

        markdown = read_spreadsheet("sheet-id")

        self.assertIn("Station results", markdown)
        self.assertEqual(
            run.call_args.args[0],
            [
                "gwscli",
                "sheets",
                "get_spreadsheet",
                "--spreadsheetId",
                "sheet-id",
                "--includeGridData=true",
            ],
        )
        self.assertNotIn("input", run.call_args.kwargs)


class SheetCommandLineTests(unittest.TestCase):
    @patch("gwscli_wrapper.__main__.read_spreadsheet", return_value="# Result")
    def test_document_type_dispatches_to_sheet_reader(self, read_spreadsheet_mock):
        from contextlib import redirect_stdout
        from io import StringIO

        stdout = StringIO()
        with redirect_stdout(stdout):
            result = main(
                [
                    "--document-type",
                    "sheets",
                    "--document-id",
                    "sheet-id",
                    "--range",
                    "Data!A1:B4",
                ]
            )

        self.assertEqual(result, 0)
        self.assertEqual(stdout.getvalue(), "# Result\n")
        read_spreadsheet_mock.assert_called_once_with(
            "sheet-id", range_name="Data!A1:B4", timeout=30
        )


if __name__ == "__main__":
    unittest.main()
