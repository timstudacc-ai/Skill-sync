"""Paragraph block authoring (ParagraphBuilder service)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any

from ..reading_docs import GwscliError
from ..styles import CaptionStyle, ParagraphStyle, TextStyle
from ..writer_common import VALID_ALIGNMENTS
from .hyperlink_builder import HyperlinkBuilder

if TYPE_CHECKING:
    from ..writing_docs import DocumentSession


def _check_style(value: Any, expected: type, name: str) -> None:
    """Reject style arguments of the wrong value-object type."""
    if value is not None and not isinstance(value, expected):
        raise GwscliError(
            f"{name} must be a {expected.__name__} or None."
        )


class ParagraphBuilder:
    """Assembles heading, paragraph, hyperlink, and caption blocks."""

    def __init__(self, session: DocumentSession) -> None:
        self._session = session
        self._hyperlinks = HyperlinkBuilder()

    def add_heading(
        self,
        text: str,
        level: int = 1,
        *,
        text_style: TextStyle | None = None,
        paragraph_style: ParagraphStyle | None = None,
    ) -> DocumentSession:
        """Append a Heading 1-6 block; style overrides are optional."""
        if not isinstance(text, str) or not text.strip():
            raise GwscliError("heading text must be a non-empty string.")
        if not isinstance(level, int) or level not in (1, 2, 3, 4, 5, 6):
            raise GwscliError("heading level must be an integer from 1 to 6.")
        _check_style(text_style, TextStyle, "text_style")
        _check_style(paragraph_style, ParagraphStyle, "paragraph_style")
        block: dict[str, Any] = {
            "type": "heading",
            "text": text,
            "level": level,
        }
        if text_style is not None:
            block["text_style"] = text_style
        if paragraph_style is not None:
            block["paragraph_style"] = paragraph_style
        self._session.blocks.append(block)
        return self._session

    def add_paragraph(
        self,
        text: str,
        *,
        bold: bool = False,
        italic: bool = False,
        alignment: str = "JUSTIFIED",
        text_style: TextStyle | None = None,
        paragraph_style: ParagraphStyle | None = None,
    ) -> DocumentSession:
        """Append a plain text paragraph with optional whole-paragraph emphasis."""
        if not isinstance(text, str) or not text:
            raise GwscliError("paragraph text must be a non-empty string.")
        if (
            not isinstance(alignment, str)
            or alignment.upper() not in VALID_ALIGNMENTS
        ):
            raise GwscliError(
                f"alignment must be one of {', '.join(VALID_ALIGNMENTS)}."
            )
        _check_style(text_style, TextStyle, "text_style")
        _check_style(paragraph_style, ParagraphStyle, "paragraph_style")
        block: dict[str, Any] = {
            "type": "paragraph",
            "text": text,
            "bold": bool(bold),
            "italic": bool(italic),
            "alignment": alignment.upper(),
        }
        if text_style is not None:
            block["text_style"] = text_style
        if paragraph_style is not None:
            block["paragraph_style"] = paragraph_style
        self._session.blocks.append(block)
        return self._session

    def add_hyperlink(
        self,
        text: str,
        url: str,
        *,
        alignment: str = "START",
        text_style: TextStyle | None = None,
        paragraph_style: ParagraphStyle | None = None,
    ) -> DocumentSession:
        """Append a paragraph whose entire text is one hyperlink."""
        runs = [self._hyperlinks.build_run(text, url)]
        return self.add_linked_paragraph(
            runs,
            alignment=alignment,
            text_style=text_style,
            paragraph_style=paragraph_style,
        )

    def add_linked_paragraph(
        self,
        runs: Sequence[Any],
        *,
        alignment: str = "JUSTIFIED",
        text_style: TextStyle | None = None,
        paragraph_style: ParagraphStyle | None = None,
    ) -> DocumentSession:
        """Append a paragraph with mixed plain and linked runs.

        A run is a plain string, a ``{text, url}`` mapping, or a ``(text, url)``
        pair; only runs with a URL become links.
        """
        if (
            not isinstance(alignment, str)
            or alignment.upper() not in VALID_ALIGNMENTS
        ):
            raise GwscliError(
                f"alignment must be one of {', '.join(VALID_ALIGNMENTS)}."
            )
        _check_style(text_style, TextStyle, "text_style")
        _check_style(paragraph_style, ParagraphStyle, "paragraph_style")
        normalized = self._hyperlinks.build_runs(runs)
        block: dict[str, Any] = {
            "type": "hyperlink_paragraph",
            "runs": normalized,
            "alignment": alignment.upper(),
        }
        if text_style is not None:
            block["text_style"] = text_style
        if paragraph_style is not None:
            block["paragraph_style"] = paragraph_style
        self._session.blocks.append(block)
        return self._session

    def add_table_caption(
        self,
        label: str,
        description: str = "",
        *,
        style: CaptionStyle | None = None,
    ) -> DocumentSession:
        """Append a start-aligned table caption (``label - description``)."""
        return self._add_caption("table_caption", label, description, style)

    def add_figure_caption(
        self,
        label: str,
        description: str = "",
        *,
        style: CaptionStyle | None = None,
    ) -> DocumentSession:
        """Append a centered figure caption (``label - description``)."""
        return self._add_caption("figure_caption", label, description, style)

    def _add_caption(
        self,
        kind: str,
        label: str,
        description: str = "",
        style: CaptionStyle | None = None,
    ) -> DocumentSession:
        if not isinstance(label, str) or not label.strip():
            raise GwscliError("caption label must be a non-empty string.")
        if not isinstance(description, str):
            raise GwscliError("caption description must be a string.")
        _check_style(style, CaptionStyle, "style")
        block: dict[str, Any] = {
            "type": kind,
            "label": label,
            "description": description,
        }
        if style is not None:
            block["style"] = style
        self._session.blocks.append(block)
        return self._session


__all__ = [
    "ParagraphBuilder",
]
