import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from gwscli_wrapper import GwscliError, parse_document, read_document
from gwscli_wrapper.__main__ import main
from gwscli_wrapper.reading_docs.common import run_gwscli_json


def docs_response():
    return {
        "content": {
            "title": "Example document",
            "tabs": [
                {
                    "tabProperties": {"title": "Overview"},
                    "documentTab": {
                        "body": {
                            "content": [
                                {
                                    "paragraph": {
                                        "elements": [
                                            {"textRun": {"content": "Split "}},
                                            {"textRun": {"content": "text\n"}},
                                            {"horizontalRule": {}},
                                        ]
                                    }
                                },
                                {
                                    "paragraph": {
                                        "bullet": {"nestingLevel": 1},
                                        "elements": [
                                            {"textRun": {"content": "List item\n"}}
                                        ],
                                    }
                                },
                                {"sectionBreak": {}},
                            ]
                        }
                    },
                },
                {
                    "tabProperties": {"title": "Data"},
                    "documentTab": {
                        "body": {
                            "content": [
                                {
                                    "table": {
                                        "tableRows": [
                                            {
                                                "tableCells": [
                                                    {
                                                        "content": [
                                                            {
                                                                "paragraph": {
                                                                    "elements": [
                                                                        {
                                                                            "textRun": {
                                                                                "content": "Name\n"
                                                                            }
                                                                        }
                                                                    ]
                                                                }
                                                            }
                                                        ]
                                                    },
                                                    {
                                                        "content": [
                                                            {
                                                                "paragraph": {
                                                                    "elements": [
                                                                        {
                                                                            "textRun": {
                                                                                "content": "Value\n"
                                                                            }
                                                                        }
                                                                    ]
                                                                }
                                                            }
                                                        ]
                                                    },
                                                ]
                                            },
                                            {
                                                "tableCells": [
                                                    {
                                                        "content": [
                                                            {
                                                                "paragraph": {
                                                                    "elements": [
                                                                        {
                                                                            "textRun": {
                                                                                "content": "A|B\n"
                                                                            }
                                                                        }
                                                                    ]
                                                                }
                                                            }
                                                        ]
                                                    },
                                                    {
                                                        "content": [
                                                            {
                                                                "paragraph": {
                                                                    "elements": [
                                                                        {
                                                                            "textRun": {
                                                                                "content": "42\n"
                                                                            }
                                                                        }
                                                                    ]
                                                                }
                                                            }
                                                        ]
                                                    },
                                                ]
                                            },
                                        ]
                                    }
                                }
                            ]
                        }
                    },
                },
            ],
        }
    }


class ParseDocumentTests(unittest.TestCase):
    def test_renders_tabs_paragraphs_lists_and_tables(self):
        markdown = parse_document(docs_response())

        self.assertIn("# Example document", markdown)
        self.assertIn("## Overview", markdown)
        self.assertIn("Split text", markdown)
        self.assertIn("  - List item", markdown)
        self.assertIn("## Data", markdown)
        self.assertIn("| Name | Value |", markdown)
        self.assertIn("| A\\|B | 42 |", markdown)
        self.assertIn("[Unsupported paragraph element: horizontalRule]", markdown)
        self.assertNotIn("sectionBreak", markdown)

    def test_supports_legacy_body_shape(self):
        payload = {
            "content": {
                "title": "Legacy",
                "body": {
                    "content": [
                        {
                            "paragraph": {
                                "elements": [{"textRun": {"content": "Text\n"}}]
                            }
                        }
                    ]
                },
            }
        }

        self.assertEqual(parse_document(payload), "# Legacy\n\nText")

    def test_rejects_unsupported_response_shape(self):
        with self.assertRaisesRegex(GwscliError, "missing tabs and legacy"):
            parse_document({"content": {"title": "No body"}})

    def test_rejects_non_object_response(self):
        with self.assertRaisesRegex(GwscliError, "expected a JSON object"):
            parse_document([])


class ReadDocumentTests(unittest.TestCase):
    @patch("gwscli_wrapper.reading_docs.common.shutil.which", return_value="/usr/bin/gwscli")
    @patch("gwscli_wrapper.reading_docs.common.subprocess.run")
    def test_invokes_read_command_with_argument_array(self, run, which):
        run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout=json.dumps(docs_response()), stderr=""
        )

        markdown = read_document("doc-id")

        self.assertIn("Example document", markdown)
        self.assertEqual(
            run.call_args.args[0],
            ["/usr/bin/gwscli", "docs", "read_doc", "--documentId", "doc-id"],
        )
        self.assertFalse(run.call_args.kwargs.get("shell", False))
        self.assertEqual(run.call_args.kwargs["timeout"], 30)
        self.assertNotIn("input", run.call_args.kwargs)
        which.assert_called_once_with("gwscli")

    @patch("gwscli_wrapper.reading_docs.common.shutil.which", return_value="gwscli")
    @patch("gwscli_wrapper.reading_docs.common.subprocess.run")
    def test_run_gwscli_json_passes_confirmation_input_when_confirmed(
        self, run, which
    ):
        run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="{}", stderr=""
        )

        run_gwscli_json(
            ["docs", "update_doc", "--documentId", "doc-id"],
            operation="Docs update",
            timeout=5,
            confirm=True,
        )

        self.assertEqual(run.call_args.kwargs["input"], "ALLOW_ONCE\n")

    @patch("gwscli_wrapper.reading_docs.common.shutil.which", return_value=None)
    def test_reports_missing_cli(self, which):
        with self.assertRaisesRegex(GwscliError, "not found on PATH"):
            read_document("doc-id")

    @patch("gwscli_wrapper.reading_docs.common.shutil.which", return_value="gwscli")
    @patch("gwscli_wrapper.reading_docs.common.subprocess.run")
    def test_reports_timeout(self, run, which):
        run.side_effect = subprocess.TimeoutExpired(cmd="gwscli", timeout=2)

        with self.assertRaisesRegex(GwscliError, "timed out"):
            read_document("doc-id", timeout=2)

    @patch("gwscli_wrapper.reading_docs.common.shutil.which", return_value="gwscli")
    @patch("gwscli_wrapper.reading_docs.common.subprocess.run")
    def test_reports_cli_failure_and_auth_guidance(self, run, which):
        run.return_value = subprocess.CompletedProcess(
            args=[], returncode=1, stdout="", stderr="permission denied"
        )

        with self.assertRaisesRegex(
            GwscliError, "permission denied.*authorize the read command"
        ):
            read_document("doc-id")

    @patch("gwscli_wrapper.reading_docs.common.shutil.which", return_value="gwscli")
    @patch("gwscli_wrapper.reading_docs.common.subprocess.run")
    def test_reports_invalid_json(self, run, which):
        run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="not json", stderr=""
        )

        with self.assertRaisesRegex(GwscliError, "invalid JSON"):
            read_document("doc-id")


class CommandLineTests(unittest.TestCase):
    @patch("gwscli_wrapper.__main__.read_document", return_value="# Result\n\nBody")
    def test_writes_markdown_to_output_file(self, read_document_mock):
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "result.md"
            stdout = io.StringIO()
            stderr = io.StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                result = main(
                    [
                        "--document-type",
                        "docs",
                        "--document-id",
                        "doc-id",
                        "--output",
                        str(output_path),
                    ]
                )

            self.assertEqual(result, 0)
            self.assertEqual(
                output_path.read_text(encoding="utf-8"), "# Result\n\nBody\n"
            )
            self.assertEqual(stdout.getvalue(), "")
            self.assertIn(str(output_path), stderr.getvalue())
            read_document_mock.assert_called_once_with("doc-id", timeout=30)

    @patch("gwscli_wrapper.__main__.read_document", return_value="# Result")
    def test_keeps_stdout_output_as_default(self, read_document_mock):
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            result = main(["--document-type", "docs", "--document-id", "doc-id"])

        self.assertEqual(result, 0)
        self.assertEqual(stdout.getvalue(), "# Result\n")


if __name__ == "__main__":
    unittest.main()
