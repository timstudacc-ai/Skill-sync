import contextlib
import io
import json
import subprocess
import unittest
from unittest.mock import patch

from gwscli_wrapper import GwscliError, parse_document, read_document
from gwscli_wrapper.__main__ import main


def paragraph(text, start, end, extra=None):
    data = {}
    if extra:
        data.update(extra)
    data["elements"] = [{"textRun": {"content": text + "\n"}}]
    return {"startIndex": start, "endIndex": end, "paragraph": data}


def table(start, end, rows):
    return {
        "startIndex": start,
        "endIndex": end,
        "table": {
            "tableRows": [
                {
                    "tableCells": [
                        {
                            "content": [
                                {
                                    "paragraph": {
                                        "elements": [
                                            {"textRun": {"content": value + "\n"}}
                                        ]
                                    }
                                }
                            ]
                        }
                        for value in row
                    ]
                }
                for row in rows
            ]
        },
    }


def payload(
    elements,
    *,
    title="Document",
    tab_id="tab-1",
    tab_title="Main",
    comment_anchors=None,
    comments=None,
    suggestions=None,
):
    document_tab = {"body": {"content": elements}}
    if comment_anchors is not None:
        document_tab["commentAnchors"] = comment_anchors
    content = {
        "title": title,
        "tabs": [
            {
                "tabProperties": {"title": tab_title, "tabId": tab_id},
                "documentTab": document_tab,
            }
        ],
    }
    if comments is not None:
        content["comments"] = comments
    if suggestions is not None:
        content["suggestions"] = suggestions
    return {"content": content}


def comment_thread(
    comment_id="comment-1",
    anchor_id="anchor-1",
    content="note",
    author="Reviewer",
    status="OPEN",
    create_time="2026-12-19T12:22:09.022Z",
    quote=None,
    replies=None,
):
    item = {
        "commentId": comment_id,
        "headPost": {
            "postId": comment_id,
            "content": content,
            "author": {"displayName": author},
            "createTime": create_time,
        },
        "status": status,
    }
    if anchor_id is not None:
        item["anchorId"] = anchor_id
    if quote is not None:
        item["plainTextQuote"] = quote
    if replies is not None:
        item["replies"] = replies
    return item


def anchor(anchor_id, ranges):
    return {anchor_id: {"anchorId": anchor_id, "ranges": ranges}}


def range_item(start, end, tab_id="tab-1", segment_id=None):
    item = {"startIndex": start, "endIndex": end, "tabId": tab_id}
    if segment_id is not None:
        item["segmentId"] = segment_id
    return item


def suggestion_thread(
    suggestion_id="sug-1",
    summary="Delete: “Changed”",
    author="Reviewer",
    status="OPEN",
    create_time="2026-12-19T12:22:20.630Z",
    replies=None,
):
    item = {
        "suggestionId": suggestion_id,
        "headPost": {
            "postId": "post-1",
            "author": {"displayName": author},
            "createTime": create_time,
        },
        "status": status,
        "summaryText": summary,
    }
    if replies is not None:
        item["replies"] = replies
    return item


class CommentRenderingTests(unittest.TestCase):
    def test_multi_paragraph_comment_appears_once_after_last_block(self):
        data = payload(
            [paragraph("First", 1, 7), paragraph("Second", 7, 14), paragraph("Third", 14, 21)],
            comment_anchors=anchor("anchor-1", [range_item(1, 14)]),
            comments=[
                comment_thread(
                    quote="First Second",
                )
            ],
        )

        markdown = parse_document(data, include_comments=True)

        self.assertEqual(markdown.count("> **Comment"), 1)
        self.assertLess(markdown.index("Second"), markdown.index("> **Comment"))
        self.assertLess(markdown.index("> **Comment"), markdown.index("Third"))
        self.assertIn("*Anchored to: “First Second”*", markdown)

    def test_resolved_status_and_replies_are_rendered(self):
        data = payload(
            [paragraph("Only", 1, 6)],
            comment_anchors=anchor("anchor-1", [range_item(1, 6)]),
            comments=[
                comment_thread(
                    content="please fix",
                    status="RESOLVED",
                    replies=[
                        {
                            "postId": "r1",
                            "content": "fixed",
                            "author": {"displayName": "Author"},
                            "createTime": "2026-12-20T10:00:00Z",
                        },
                        {
                            "postId": "r2",
                            "content": "deleted reply",
                            "deleted": True,
                            "author": {"displayName": "Author"},
                        },
                        {
                            "postId": "r3",
                            "author": {"displayName": "Author"},
                            "createTime": "2026-12-21T10:00:00Z",
                            "commentAction": "RESOLVE",
                        },
                    ],
                )
            ],
        )

        markdown = parse_document(data, include_comments=True)

        self.assertIn(
            "> **Comment · Reviewer · RESOLVED · 2026-12-19**", markdown
        )
        self.assertIn(
            "> Reply · Author · 2026-12-20: fixed", markdown
        )
        self.assertNotIn("deleted reply", markdown)
        self.assertIn("> *resolved the thread*", markdown)

    def test_comment_without_anchor_goes_to_appendix(self):
        data = payload(
            [paragraph("Body", 1, 6)],
            comment_anchors=anchor("anchor-1", [range_item(1, 6)]),
            comments=[comment_thread(anchor_id=None, quote="Body")],
        )

        markdown = parse_document(data, include_comments=True)

        self.assertIn("## Comments and suggestions outside the rendered text", markdown)
        self.assertIn("> **Comment · Reviewer · OPEN · 2026-12-19**", markdown)
        appendix = markdown.split(
            "## Comments and suggestions outside the rendered text", 1
        )[1]
        self.assertIn('*Anchored to: “Body”*', appendix)

    def test_segment_anchor_goes_to_appendix(self):
        data = payload(
            [paragraph("Body", 1, 6)],
            comment_anchors=anchor(
                "anchor-1", [range_item(1, 6, segment_id="header-1")]
            ),
            comments=[comment_thread(quote="Header text")],
        )

        markdown = parse_document(data, include_comments=True)

        self.assertIn("## Comments and suggestions outside the rendered text", markdown)
        self.assertIn(
            "> **Comment · Reviewer · OPEN · 2026-12-19 · Tab: Main**", markdown
        )

    def test_table_anchor_renders_after_table_with_quote(self):
        data = payload(
            [table(1, 10, [["Name", "Value"], ["A", "B"]])],
            comment_anchors=anchor("anchor-1", [range_item(1, 10)]),
            comments=[comment_thread(quote="Name Value")],
        )

        markdown = parse_document(data, include_comments=True)

        table_text = "| Name | Value |\n| --- | --- |\n| A | B |"
        self.assertIn(table_text, markdown)
        self.assertLess(markdown.index(table_text), markdown.index("> **Comment"))
        self.assertIn("*Anchored to: “Name Value”*", markdown)

    def test_same_indexes_in_two_tabs_do_not_cross_place(self):
        data = {
            "content": {
                "title": "Doc",
                "tabs": [
                    {
                        "tabProperties": {"title": "First", "tabId": "tab-1"},
                        "documentTab": {
                            "body": {"content": [paragraph("Alpha", 1, 7)]},
                            "commentAnchors": anchor(
                                "anchor-1", [range_item(1, 7, tab_id="tab-1")]
                            ),
                        },
                    },
                    {
                        "tabProperties": {"title": "Second", "tabId": "tab-2"},
                        "documentTab": {
                            "body": {"content": [paragraph("Beta", 1, 6)]}
                        },
                    },
                ],
                "comments": [comment_thread()],
            }
        }

        markdown = parse_document(data, include_comments=True)

        self.assertEqual(markdown.count("> **Comment"), 1)
        self.assertLess(markdown.index("Alpha"), markdown.index("> **Comment"))
        self.assertLess(markdown.index("> **Comment"), markdown.index("Second"))


class SuggestionRenderingTests(unittest.TestCase):
    def test_suggestion_marker_attaches_after_paragraph(self):
        changed_paragraph = paragraph(
            "Changed",
            8,
            16,
            extra={"suggestedParagraphStyleChanges": {"sug-1": {}}},
        )
        data = payload(
            [paragraph("Before", 1, 8), changed_paragraph],
            suggestions=[suggestion_thread()],
        )

        markdown = parse_document(data, include_suggestions=True)

        self.assertEqual(markdown.count("> **Suggestion"), 1)
        self.assertIn(
            "> **Suggestion · Reviewer · OPEN · 2026-12-19**", markdown
        )
        self.assertIn("> Delete: “Changed”", markdown)
        self.assertLess(markdown.index("Changed"), markdown.index("> **Suggestion"))

    def test_text_run_marker_uses_enclosing_span(self):
        changed = {
            "startIndex": 8,
            "endIndex": 16,
            "paragraph": {
                "elements": [
                    {
                        "startIndex": 8,
                        "endIndex": 15,
                        "textRun": {"content": "Changed"},
                    },
                    {
                        "startIndex": 15,
                        "endIndex": 16,
                        "textRun": {
                            "content": "\n",
                            "suggestedDeletionIds": ["sug-1"],
                        },
                    },
                ]
            },
        }
        data = payload(
            [paragraph("Before", 1, 8), changed],
            suggestions=[suggestion_thread()],
        )

        markdown = parse_document(data, include_suggestions=True)

        self.assertEqual(markdown.count("> **Suggestion"), 1)
        self.assertLess(markdown.index("Changed"), markdown.index("> **Suggestion"))

    def test_include_suggestions_only_does_not_render_comments(self):
        changed_paragraph = paragraph(
            "Changed",
            8,
            16,
            extra={"suggestedParagraphStyleChanges": {"sug-1": {}}},
        )
        data = payload(
            [paragraph("Before", 1, 8), changed_paragraph],
            comment_anchors=anchor("anchor-1", [range_item(1, 8)]),
            comments=[comment_thread()],
            suggestions=[suggestion_thread()],
        )

        markdown = parse_document(data, include_suggestions=True)

        self.assertIn("> **Suggestion", markdown)
        self.assertNotIn("> **Comment", markdown)


class AnnotationValidationTests(unittest.TestCase):
    def test_missing_comments_with_flag_renders_no_callouts(self):
        data = payload([paragraph("Body", 1, 6)])

        markdown = parse_document(data, include_comments=True)

        self.assertEqual(markdown, "# Document\n\nBody")

    def test_missing_suggestions_with_flag_renders_no_callouts(self):
        data = payload([paragraph("Body", 1, 6)])

        markdown = parse_document(data, include_suggestions=True)

        self.assertEqual(markdown, "# Document\n\nBody")

    def test_missing_both_arrays_with_both_flags_renders_no_callouts(self):
        data = payload([paragraph("Body", 1, 6)])

        markdown = parse_document(
            data, include_comments=True, include_suggestions=True
        )

        self.assertEqual(markdown, "# Document\n\nBody")

    def test_malformed_comments_array_with_flag_raises(self):
        data = payload([paragraph("Body", 1, 6)], comments={"bad": True})

        with self.assertRaisesRegex(GwscliError, "comments must be an array"):
            parse_document(data, include_comments=True)

    def test_malformed_suggestions_array_with_flag_raises(self):
        data = payload(
            [paragraph("Body", 1, 6)], suggestions="not-a-list"
        )

        with self.assertRaisesRegex(GwscliError, "suggestions must be an array"):
            parse_document(data, include_suggestions=True)

    def test_comments_ignored_when_flag_is_off(self):
        data = payload(
            [paragraph("Body", 1, 6)],
            comment_anchors=anchor("anchor-1", [range_item(1, 6)]),
            comments=[comment_thread()],
        )

        self.assertEqual(parse_document(data), "# Document\n\nBody")

    def test_legacy_body_without_spans_uses_appendix(self):
        data = {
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
                "comments": [comment_thread(quote="Text")],
            }
        }

        markdown = parse_document(data, include_comments=True)

        self.assertIn("## Comments and suggestions outside the rendered text", markdown)
        self.assertIn("> **Comment", markdown)


class AnnotationFetchTests(unittest.TestCase):
    @patch("gwscli_wrapper.reading_docs.common.shutil.which", return_value="gwscli")
    @patch("gwscli_wrapper.reading_docs.common.subprocess.run")
    def test_flags_add_comments_included_argument(self, run, which):
        run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps(payload([paragraph("Body", 1, 6)], comments=[])),
            stderr="",
        )

        read_document("doc-id", include_comments=True)

        self.assertEqual(
            run.call_args.args[0],
            [
                "gwscli",
                "docs",
                "read_doc",
                "--documentId",
                "doc-id",
                "--commentsIncluded",
            ],
        )

    @patch("gwscli_wrapper.__main__.read_document", return_value="# Result")
    def test_cli_forwards_docs_annotation_flags(self, read_document_mock):
        with contextlib.redirect_stdout(io.StringIO()):
            result = main(
                [
                    "--document-type",
                    "docs",
                    "--document-id",
                    "doc-id",
                    "--include-comments",
                    "--include-suggestions",
                ]
            )

        self.assertEqual(result, 0)
        read_document_mock.assert_called_once_with(
            "doc-id",
            timeout=30,
            include_comments=True,
            include_suggestions=True,
        )

    def test_cli_rejects_annotation_flags_for_sheets(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit):
            main(
                [
                    "--document-type",
                    "sheets",
                    "--document-id",
                    "sheet-id",
                    "--include-comments",
                ]
            )

        self.assertIn("only valid when --document-type is docs", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
