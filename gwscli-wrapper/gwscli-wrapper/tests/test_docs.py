import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from gwscli_wrapper import (
    GwscliError,
    extract_document_links,
    parse_document,
    parse_document_links,
    read_document,
    read_document_raw,
)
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


def link_run(content, url=None):
    run = {"content": content}
    if url is not None:
        run["textStyle"] = {"link": {"url": url}}
    return {"textRun": run}


def heading_paragraph(text):
    return {
        "paragraph": {
            "paragraphStyle": {"namedStyleType": "HEADING_2"},
            "elements": [{"textRun": {"content": f"{text}\n"}}],
        }
    }


def link_paragraph(elements):
    return {"paragraph": {"elements": elements}}


def tab_section(tab_id, title, elements):
    return {
        "tabProperties": {"tabId": tab_id, "title": title},
        "documentTab": {"body": {"content": elements}},
    }


def paragraph_links_response():
    elements = [
        link_run("See "),
        link_run("Example", "https://example.test/a"),
        link_run(" site", "https://example.test/a"),
        link_run(", "),
        link_run("Other\n", "https://example.test/b"),
    ]
    empty_and_bad = link_run_paragraph()
    return {
        "content": {
            "title": "Links",
            "tabs": [
                tab_section(
                    "t.0",
                    "Main",
                    [
                        heading_paragraph("References"),
                        link_paragraph(elements),
                        empty_and_bad,
                    ],
                )
            ],
        }
    }


def link_run_paragraph():
    return link_paragraph(
        [
            {"textRun": {"content": "Empty", "textStyle": {"link": {"url": ""}}}},
            {"textRun": {"content": "Bad", "textStyle": {"link": {"url": 7}}}},
            link_run(" Missing"),
        ]
    )


class ParseDocumentLinksTests(unittest.TestCase):
    def test_extracts_paragraph_links_with_split_runs_and_heading(self):
        links = parse_document_links(paragraph_links_response())

        self.assertEqual(
            links,
            [
                {
                    "label": "Example site",
                    "url": "https://example.test/a",
                    "tab_id": "t.0",
                    "tab_title": "Main",
                    "paragraph_index": 1,
                    "heading": "References",
                    "context": "See Example site, Other",
                },
                {
                    "label": "Other",
                    "url": "https://example.test/b",
                    "tab_id": "t.0",
                    "tab_title": "Main",
                    "paragraph_index": 1,
                    "heading": "References",
                    "context": "See Example site, Other",
                },
            ],
        )
        for link in links:
            self.assertEqual(
                set(link),
                {
                    "label",
                    "url",
                    "tab_id",
                    "tab_title",
                    "paragraph_index",
                    "heading",
                    "context",
                },
            )

    def test_extracts_links_from_table_cells_and_table_of_contents(self):
        payload = {
            "content": {
                "tabs": [
                    tab_section(
                        "t.1",
                        "Data",
                        [
                            heading_paragraph("Table Heading"),
                            {
                                "table": {
                                    "tableRows": [
                                        {
                                            "tableCells": [
                                                {
                                                    "content": [
                                                        link_paragraph(
                                                            [
                                                                link_run("Cell "),
                                                                link_run(
                                                                    "link\n",
                                                                    "https://example.test/cell",
                                                                ),
                                                            ]
                                                        )
                                                    ]
                                                }
                                            ]
                                        }
                                    ]
                                }
                            },
                            {
                                "tableOfContents": {
                                    "content": [
                                        link_paragraph(
                                            [
                                                link_run(
                                                    "TOC link\n",
                                                    "https://example.test/toc",
                                                )
                                            ]
                                        )
                                    ]
                                }
                            },
                        ],
                    )
                ]
            }
        }

        links = parse_document_links(payload)

        self.assertEqual(
            links,
            [
                {
                    "label": "link",
                    "url": "https://example.test/cell",
                    "tab_id": "t.1",
                    "tab_title": "Data",
                    "paragraph_index": 1,
                    "heading": "Table Heading",
                    "context": "Cell link",
                },
                {
                    "label": "TOC link",
                    "url": "https://example.test/toc",
                    "tab_id": "t.1",
                    "tab_title": "Data",
                    "paragraph_index": 2,
                    "heading": "Table Heading",
                    "context": "TOC link",
                },
            ],
        )

    def test_extracts_links_across_multiple_tabs_in_document_order(self):
        payload = {
            "content": {
                "tabs": [
                    tab_section(
                        "t.0",
                        "First",
                        [
                            heading_paragraph("First Heading"),
                            link_paragraph(
                                [link_run("First link\n", "https://example.test/1")]
                            ),
                        ],
                    ),
                    tab_section(
                        "t.1",
                        "Second",
                        [
                            link_paragraph(
                                [link_run("Second link\n", "https://example.test/2")]
                            ),
                            heading_paragraph("Later Heading"),
                            link_paragraph(
                                [link_run("Later link\n", "https://example.test/3")]
                            ),
                        ],
                    ),
                ]
            }
        }

        links = parse_document_links(payload)

        self.assertEqual(
            [
                (link["url"], link["tab_id"], link["tab_title"], link["heading"], link["paragraph_index"])
                for link in links
            ],
            [
                ("https://example.test/1", "t.0", "First", "First Heading", 1),
                ("https://example.test/2", "t.1", "Second", "", 0),
                ("https://example.test/3", "t.1", "Second", "Later Heading", 2),
            ],
        )

    def test_extracts_links_from_legacy_body(self):
        payload = {
            "content": {
                "title": "Legacy",
                "body": {
                    "content": [
                        heading_paragraph("Legacy Heading"),
                        link_paragraph(
                            [link_run("Legacy link\n", "https://example.test/legacy")]
                        ),
                    ]
                },
            }
        }

        self.assertEqual(
            parse_document_links(payload),
            [
                {
                    "label": "Legacy link",
                    "url": "https://example.test/legacy",
                    "tab_id": None,
                    "tab_title": "",
                    "paragraph_index": 1,
                    "heading": "Legacy Heading",
                    "context": "Legacy link",
                }
            ],
        )

    def test_rejects_malformed_shapes(self):
        cases = [
            ([], "expected a JSON object"),
            ({"content": []}, "missing object at 'content'"),
            ({"content": {"title": "No body"}}, "missing tabs and legacy"),
            (
                {"content": {"tabs": [{"tabProperties": {"title": "Bad"}}]}},
                "tab is missing 'documentTab.body.content'",
            ),
            (
                {
                    "content": {
                        "body": {
                            "content": [
                                {"paragraph": {"elements": "bad"}},
                            ]
                        }
                    }
                },
                "paragraph elements must be a list",
            ),
            (
                {
                    "content": {
                        "body": {
                            "content": [
                                {"table": {"tableRows": "bad"}},
                            ]
                        }
                    }
                },
                "malformed table",
            ),
        ]
        for payload, message in cases:
            with self.subTest(message=message):
                with self.assertRaisesRegex(GwscliError, message):
                    parse_document_links(payload)


class ReadDocumentRawTests(unittest.TestCase):
    @patch("gwscli_wrapper.reading_docs.common.shutil.which", return_value="/usr/bin/gwscli")
    @patch("gwscli_wrapper.reading_docs.common.subprocess.run")
    def test_returns_content_mapping_and_passes_comments_flag(self, run, which):
        payload = docs_response()
        run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout=json.dumps(payload), stderr=""
        )

        document = read_document_raw("doc-id", include_suggestions=True, timeout=12)

        self.assertEqual(document, payload["content"])
        self.assertEqual(
            run.call_args.args[0],
            [
                "/usr/bin/gwscli",
                "docs",
                "read_doc",
                "--documentId",
                "doc-id",
                "--commentsIncluded",
            ],
        )
        self.assertEqual(run.call_args.kwargs["timeout"], 12)
        self.assertFalse(run.call_args.kwargs.get("shell", False))

    @patch("gwscli_wrapper.reading_docs.common.shutil.which", return_value="gwscli")
    @patch("gwscli_wrapper.reading_docs.common.subprocess.run")
    def test_rejects_malformed_raw_response(self, run, which):
        run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout=json.dumps({"content": []}), stderr=""
        )

        with self.assertRaisesRegex(GwscliError, "missing object at 'content'"):
            read_document_raw("doc-id")

    @patch("gwscli_wrapper.reading_docs.documents.read_document_raw")
    def test_extract_document_links_uses_raw_reader(self, raw_mock):
        raw_mock.return_value = paragraph_links_response()["content"]

        links = extract_document_links("doc-id", timeout=5, executable="/cli")

        raw_mock.assert_called_once_with("doc-id", timeout=5, executable="/cli")
        self.assertEqual(
            [link["url"] for link in links],
            ["https://example.test/a", "https://example.test/b"],
        )


class StructuredReadExportTests(unittest.TestCase):
    def test_structured_apis_are_exported_from_both_packages(self):
        import gwscli_wrapper
        from gwscli_wrapper import reading_docs

        names = (
            "read_document_raw",
            "parse_document_links",
            "extract_document_links",
        )
        for name in names:
            with self.subTest(name=name):
                self.assertIn(name, gwscli_wrapper.__all__)
                self.assertIn(name, reading_docs.__all__)
                self.assertTrue(hasattr(gwscli_wrapper, name))
                self.assertTrue(hasattr(reading_docs, name))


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


    @patch(
        "gwscli_wrapper.__main__.extract_document_links",
        return_value=[{"label": "Link", "url": "https://example.test"}],
    )
    def test_writes_links_json_to_stdout(self, extract_mock):
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            result = main(
                [
                    "--document-type",
                    "docs",
                    "--document-id",
                    "doc-id",
                    "--links-json",
                ]
            )

        self.assertEqual(result, 0)
        self.assertEqual(
            json.loads(stdout.getvalue()),
            [{"label": "Link", "url": "https://example.test"}],
        )
        extract_mock.assert_called_once_with("doc-id", timeout=30)

    @patch(
        "gwscli_wrapper.__main__.extract_document_links",
        return_value=[{"label": "Link", "url": "https://example.test"}],
    )
    def test_writes_links_json_to_output_file(self, extract_mock):
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "links.json"
            stdout = io.StringIO()
            stderr = io.StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                result = main(
                    [
                        "--document-type",
                        "docs",
                        "--document-id",
                        "doc-id",
                        "--links-json",
                        "--output",
                        str(output_path),
                    ]
                )

            self.assertEqual(result, 0)
            self.assertEqual(
                json.loads(output_path.read_text(encoding="utf-8")),
                [{"label": "Link", "url": "https://example.test"}],
            )
            self.assertEqual(stdout.getvalue(), "")
            self.assertIn(str(output_path), stderr.getvalue())

    @patch(
        "gwscli_wrapper.__main__.read_document_raw",
        return_value={"title": "Raw", "body": {"content": []}},
    )
    def test_writes_raw_json_and_forwards_annotation_flags(self, raw_mock):
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            result = main(
                [
                    "--document-type",
                    "docs",
                    "--document-id",
                    "doc-id",
                    "--raw-json",
                    "--include-comments",
                    "--include-suggestions",
                ]
            )

        self.assertEqual(result, 0)
        self.assertEqual(
            json.loads(stdout.getvalue()),
            {"title": "Raw", "body": {"content": []}},
        )
        self.assertIn('  "title": "Raw"', stdout.getvalue())
        raw_mock.assert_called_once_with(
            "doc-id",
            include_comments=True,
            include_suggestions=True,
            timeout=30,
        )

    def test_rejects_both_json_flags_together(self):
        stderr = io.StringIO()
        with (
            redirect_stderr(stderr),
            self.assertRaises(SystemExit),
        ):
            main(
                [
                    "--document-type",
                    "docs",
                    "--document-id",
                    "doc-id",
                    "--links-json",
                    "--raw-json",
                ]
            )

        self.assertIn("cannot be used together", stderr.getvalue())

    def test_rejects_json_flags_for_sheets(self):
        for flag in ("--links-json", "--raw-json"):
            with self.subTest(flag=flag):
                stderr = io.StringIO()
                with redirect_stderr(stderr), self.assertRaises(SystemExit):
                    main(
                        [
                            "--document-type",
                            "sheets",
                            "--document-id",
                            "sheet-id",
                            flag,
                        ]
                    )

                self.assertIn(
                    "only valid when --document-type is docs",
                    stderr.getvalue(),
                )


if __name__ == "__main__":
    unittest.main()

