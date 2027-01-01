"""Render parsed Markdown into native Google Docs bodies.

Native Docs are rewritten in place through the shared document session so
their Drive file ID, and therefore NotebookLM source references, stay valid.
"""

from __future__ import annotations

import re

from gwscli_wrapper.cli_runner import is_auth_message
from gwscli_wrapper.reading_docs import GwscliError
from gwscli_wrapper.styles import TextStyle
from gwscli_wrapper.writing_docs import DocumentSession

from ..domain.errors import AuthenticationError, DocumentRenderError
from .blocks import (
    CodeBlock,
    HeadingBlock,
    ListBlock,
    ParagraphBlock,
    RuleBlock,
    TableBlock,
)
from .markdown_parser import MarkdownBlockParser

_H1_RE = re.compile(r"^\s{0,3}#\s+\S")
# Code blocks render as monospace paragraphs because the Docs builder has no
# code-block primitive.
_CODE_STYLE = TextStyle(font_family="Courier New", font_size=10)


class MarkdownDocumentWriter:
    """Prepares Markdown for Drive import and replaces native Doc bodies."""

    def __init__(self, parser: MarkdownBlockParser | None = None) -> None:
        self._parser = parser or MarkdownBlockParser()

    def prepare_import_text(
        self,
        markdown_text: str,
        *,
        fallback_title: str,
    ) -> str:
        """Ensure Markdown sent for Drive conversion begins with an H1.

        Args:
            markdown_text: Raw local Markdown content.
            fallback_title: Text for the prepended H1 when none exists.

        Returns:
            The original text, minus a BOM, or the text with a synthesized
            `# <fallback_title>` heading prepended.

        Note:
            The rule matches `MarkdownBlockParser.parse` so the imported Doc
            and later in-place updates share the same leading-heading
            structure that the document session requires.
        """
        text = markdown_text.lstrip("\ufeff")
        pitch = fallback_title.strip() or "Untitled"
        for line in text.splitlines():
            if line.strip():
                if _H1_RE.match(line):
                    return text
                break
        return f"# {pitch}\n\n{text}"

    def replace_native_doc(
        self,
        document_id: str,
        markdown_text: str,
        *,
        fallback_title: str,
    ) -> None:
        """Replace the body of an existing native Doc from Markdown.

        Args:
            document_id: Drive ID of the native Doc to rewrite in place.
            markdown_text: Local Markdown content.
            fallback_title: Heading text when the document has no H1.

        Raises:
            AuthenticationError: `auth_expired` with manual login guidance
                when gwscli authentication is missing.
            DocumentRenderError: `document_render_failed` when parsing,
                saving, or verification fails.

        Note:
            Saving and verification are staged rather than transactional; a
            failed update can leave an intermediate body that the next update
            repairs by replacing it again. Verification check names are kept
            in the error details for diagnosis.
        """
        try:
            blocks = self._parser.parse(
                markdown_text, fallback_title=fallback_title
            )
            session = DocumentSession.open(document_id)
            builder = session.builder
            for block in blocks:
                if isinstance(block, HeadingBlock):
                    builder.add_heading(block.text, level=block.level)
                elif isinstance(block, ParagraphBlock):
                    self._add_paragraph(builder, block)
                elif isinstance(block, ListBlock):
                    if block.ordered:
                        builder.add_numbered_list(list(block.items))
                    else:
                        builder.add_bullet_list(list(block.items))
                elif isinstance(block, TableBlock):
                    builder.add_table(
                        list(block.headers),
                        [list(row) for row in block.rows],
                    )
                elif isinstance(block, CodeBlock):
                    code_lines = block.text.splitlines() or [""]
                    for code_line in code_lines:
                        builder.add_paragraph(
                            code_line if code_line else " ",
                            text_style=_CODE_STYLE,
                        )
                elif isinstance(block, RuleBlock):
                    builder.add_paragraph("----------")
            session.save()
            checks = session.verify()
        except AuthenticationError:
            raise
        except DocumentRenderError:
            raise
        except GwscliError as error:
            if is_auth_message(str(error)):
                raise AuthenticationError(
                    "gwscli Docs update failed because Google authentication "
                    "is missing or expired. Run `gwscli auth login` manually "
                    "in your terminal, then rerun this command.",
                    code="auth_expired",
                    details={"tool": "gwscli", "document_id": document_id},
                ) from error
            raise DocumentRenderError(
                f"Failed to update native Doc {document_id}: {error}",
                code="document_render_failed",
                details={"document_id": document_id},
            ) from error
        except Exception as error:
            raise DocumentRenderError(
                f"Failed to update native Doc {document_id}: {error}",
                code="document_render_failed",
                details={"document_id": document_id},
            ) from error
        failed = sorted(name for name, passed in checks.items() if not passed)
        if failed:
            raise DocumentRenderError(
                f"Native Doc {document_id} verification failed: "
                + ", ".join(failed),
                code="document_render_failed",
                details={
                    "document_id": document_id,
                    "failed_checks": failed,
                },
            )

    @staticmethod
    def _add_paragraph(builder: object, block: ParagraphBlock) -> None:
        """Render a paragraph, using the linked builder when links exist.

        Plain paragraphs use `block.text` directly because the builder has no
        reason to receive run segments without links.
        """
        if block.runs and any(run.url for run in block.runs):
            runs: list[object] = []
            for run in block.runs:
                if not run.text:
                    continue
                if run.url:
                    runs.append({"text": run.text, "url": run.url})
                else:
                    runs.append(run.text)
            if runs:
                builder.add_linked_paragraph(runs)
                return
        if block.text:
            builder.add_paragraph(block.text)
