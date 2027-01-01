"""Offline tests for Markdown block parsing and document writing helpers."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from gwscli_wrapper.reading_docs import GwscliError

from nlm_llm_wiki.domain.errors import AuthenticationError, DocumentRenderError
from nlm_llm_wiki.writing.blocks import (
    CodeBlock,
    HeadingBlock,
    ListBlock,
    ParagraphBlock,
    RuleBlock,
    TableBlock,
)
from nlm_llm_wiki.writing.document_writer import MarkdownDocumentWriter
from nlm_llm_wiki.writing.markdown_parser import MarkdownBlockParser


class MarkdownParserTests(unittest.TestCase):
    def test_parses_supported_blocks_and_prepends_missing_h1(self):
        markdown = (
            "## Section\n\n"
            "Hello **world** and [site](https://example.test).\n"
            "![image](pic.png) kept.\n\n"
            "- first\n"
            "- second\n\n"
            "1. one\n"
            "2. two\n\n"
            "| A | B |\n"
            "| --- | --- |\n"
            "| 1 | 2 |\n\n"
            "```python\n"
            "print('x')\n"
            "```\n\n"
            "---\n"
        )
        blocks = MarkdownBlockParser().parse(
            markdown, fallback_title="artifacts/doc.md"
        )
        self.assertIsInstance(blocks[0], HeadingBlock)
        self.assertEqual(blocks[0], HeadingBlock(1, "artifacts/doc.md"))
        self.assertEqual(blocks[1], HeadingBlock(2, "Section"))
        paragraph = blocks[2]
        self.assertIsInstance(paragraph, ParagraphBlock)
        self.assertIn("Hello world and site.", paragraph.text)
        self.assertIn("![image](pic.png) kept.", paragraph.text)
        urls = [run.url for run in paragraph.runs if run.url]
        self.assertEqual(urls, ["https://example.test"])
        self.assertEqual(
            blocks[3], ListBlock(False, ("first", "second"))
        )
        self.assertEqual(
            blocks[4], ListBlock(True, ("one", "two"))
        )
        self.assertEqual(
            blocks[5], TableBlock(("A", "B"), (("1", "2"),))
        )
        self.assertEqual(blocks[6], CodeBlock("print('x')"))
        self.assertIsInstance(blocks[7], RuleBlock)

    def test_existing_h1_is_kept(self):
        blocks = MarkdownBlockParser().parse(
            "# Existing\n\nBody", fallback_title="fallback.md"
        )
        self.assertEqual(blocks[0], HeadingBlock(1, "Existing"))
        self.assertEqual(blocks[1], ParagraphBlock("Body"))

    def test_empty_markdown_gets_fallback_heading(self):
        blocks = MarkdownBlockParser().parse("", fallback_title="a.md")
        self.assertEqual(blocks, [HeadingBlock(1, "a.md")])

    def test_missing_h1_prepends_cleaned_fallback_title(self):
        blocks = MarkdownBlockParser().parse(
            "Body only", fallback_title="**a.md**"
        )
        self.assertEqual(
            blocks,
            [HeadingBlock(1, "a.md"), ParagraphBlock("Body only")],
        )

    def test_list_items_keep_hard_wrapped_continuation_lines(self):
        markdown = (
            "# Title\n\n"
            "- first line\n"
            "  continues here\n"
            "- second item\n\n"
            "1. ordered one\n"
            "   continues too\n"
            "2. ordered two\n"
        )
        blocks = MarkdownBlockParser().parse(markdown, fallback_title="a.md")
        self.assertEqual(
            blocks[1],
            ListBlock(False, ("first line continues here", "second item")),
        )
        self.assertEqual(
            blocks[2],
            ListBlock(True, ("ordered one continues too", "ordered two")),
        )

    def test_nested_lists_are_flattened_into_enclosing_list(self):
        markdown = (
            "# Title\n\n"
            "- parent\n"
            "  - child one\n"
            "    1. deep ordered\n"
            "  - child two\n"
            "- sibling\n"
        )
        blocks = MarkdownBlockParser().parse(markdown, fallback_title="a.md")
        self.assertEqual(
            blocks[1],
            ListBlock(
                False,
                ("parent", "child one", "deep ordered", "child two", "sibling"),
            ),
        )

    def test_escaped_markdown_characters_stay_literal(self):
        markdown = (
            "# Title\n\n"
            r"\*not italic\* \# not heading \\ \[x\]"
            "\n"
        )
        blocks = MarkdownBlockParser().parse(markdown, fallback_title="a.md")
        self.assertEqual(
            blocks[1],
            ParagraphBlock(r"*not italic* # not heading \ [x]"),
        )

    def test_bom_and_crlf_input_are_normalized(self):
        markdown = (
            "\ufeff# Title\r\n\r\n"
            "Body line\r\nsecond line\r\n\r\n"
            "- item one\r\n- item two\r\n"
        )
        blocks = MarkdownBlockParser().parse(markdown, fallback_title="a.md")
        self.assertEqual(blocks[0], HeadingBlock(1, "Title"))
        self.assertEqual(blocks[1], ParagraphBlock("Body line second line"))
        self.assertEqual(
            blocks[2], ListBlock(False, ("item one", "item two"))
        )

    def test_inline_links_and_images(self):
        markdown = (
            "# Title\n\n"
            'See [docs](https://example.test "Title") and ![alt](img.png) '
            "plus <https://auto.test>.\n"
        )
        blocks = MarkdownBlockParser().parse(markdown, fallback_title="a.md")
        paragraph = blocks[1]
        self.assertIsInstance(paragraph, ParagraphBlock)
        self.assertEqual(
            paragraph.text,
            "See docs and ![alt](img.png) plus https://auto.test.",
        )
        self.assertEqual(
            [(run.text, run.url) for run in paragraph.runs if run.url],
            [
                ("docs", "https://example.test"),
                ("https://auto.test", "https://auto.test"),
            ],
        )

    def test_gfm_tables_and_strikethrough(self):
        markdown = (
            "# Title\n\n"
            "~~removed~~ stays readable.\n\n"
            "| Col A | Col B |\n"
            "| --- | --- |\n"
            "| *one* | ~~two~~ |\n"
            "| three | |\n"
        )
        blocks = MarkdownBlockParser().parse(markdown, fallback_title="a.md")
        self.assertEqual(blocks[1], ParagraphBlock("removed stays readable."))
        self.assertEqual(
            blocks[2],
            TableBlock(("Col A", "Col B"), (("one", "two"), ("three", ""))),
        )

    def test_unsupported_blocks_degrade_to_literal_paragraph_text(self):
        markdown = "# Title\n\n<div>raw</div>\n\n> quoted **text**\n"
        blocks = MarkdownBlockParser().parse(markdown, fallback_title="a.md")
        self.assertEqual(blocks[1], ParagraphBlock("<div>raw</div>"))
        self.assertEqual(blocks[2], ParagraphBlock("quoted text"))


class DocumentWriterTests(unittest.TestCase):
    def test_prepare_import_text_adds_h1_only_when_missing(self):
        writer = MarkdownDocumentWriter()
        self.assertEqual(
            writer.prepare_import_text("Body", fallback_title="a.md"),
            "# a.md\n\nBody",
        )
        existing = "\n# Title\n\nBody"
        self.assertEqual(
            writer.prepare_import_text(existing, fallback_title="a.md"),
            existing,
        )

    def test_replace_native_doc_calls_builder_and_verifies(self):
        class FakeBuilder:
            def __init__(self):
                self.calls = []

            def add_heading(self, text, level=1):
                self.calls.append(("heading", text, level))

            def add_paragraph(self, text, **kwargs):
                self.calls.append(("paragraph", text, kwargs))

            def add_linked_paragraph(self, runs, **kwargs):
                self.calls.append(("linked", runs, kwargs))

            def add_bullet_list(self, items, **kwargs):
                self.calls.append(("bullets", items))

            def add_numbered_list(self, items, **kwargs):
                self.calls.append(("numbered", items))

            def add_table(self, headers, rows, **kwargs):
                self.calls.append(("table", headers, rows))

        holder = []

        class FakeSession:
            def __init__(self):
                self.builder = FakeBuilder()
                self.saved = False
                self.verified = False

            @classmethod
            def open(cls, document_id):
                instance = holder[0]
                instance.document_id = document_id
                return instance

            def save(self):
                self.saved = True

            def verify(self):
                self.verified = True
                return {"same_document_id": True, "headings_ok": True}

        session = FakeSession()
        holder.append(session)
        markdown = (
            "# Title\n\n"
            "Paragraph [link](https://example.test).\n\n"
            "- item\n\n"
            "| H |\n| --- |\n| C |\n\n"
            "```\ncode\n```\n\n"
            "---\n"
        )
        writer = MarkdownDocumentWriter()
        with patch(
            "nlm_llm_wiki.writing.document_writer.DocumentSession",
            FakeSession,
        ):
            writer.replace_native_doc(
                "doc-1", markdown, fallback_title="a.md"
            )
        calls = session.builder.calls
        self.assertEqual(calls[0], ("heading", "Title", 1))
        self.assertEqual(calls[1][0], "linked")
        self.assertEqual(calls[2], ("bullets", ["item"]))
        self.assertEqual(calls[3][0], "table")
        self.assertEqual(calls[4][0], "paragraph")
        self.assertTrue(session.saved)
        self.assertTrue(session.verified)

    def test_replace_native_doc_raises_on_failed_verification(self):
        class FakeSession:
            class Builder:
                def add_heading(self, *args, **kwargs):
                    pass

            def __init__(self):
                self.builder = self.Builder()

            @classmethod
            def open(cls, document_id):
                return cls()

            def save(self):
                pass

            def verify(self):
                return {"headings_ok": False}

        with patch(
            "nlm_llm_wiki.writing.document_writer.DocumentSession",
            FakeSession,
        ):
            with self.assertRaises(DocumentRenderError) as context:
                MarkdownDocumentWriter().replace_native_doc(
                    "doc-1", "# Title", fallback_title="a.md"
                )
        self.assertIn("headings_ok", context.exception.message)

    def test_replace_native_doc_maps_auth_error(self):
        class FakeSession:
            @classmethod
            def open(cls, document_id):
                raise GwscliError("permission denied; login required")

        with patch(
            "nlm_llm_wiki.writing.document_writer.DocumentSession",
            FakeSession,
        ):
            with self.assertRaises(AuthenticationError):
                MarkdownDocumentWriter().replace_native_doc(
                    "doc-1", "# Title", fallback_title="a.md"
                )


if __name__ == "__main__":
    unittest.main()
