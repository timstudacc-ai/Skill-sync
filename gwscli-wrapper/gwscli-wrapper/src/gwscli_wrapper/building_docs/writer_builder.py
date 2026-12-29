"""In-memory block assembly (DocumentBuilder facade)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from ..styles import (
    CaptionStyle,
    ListStyle,
    ParagraphStyle,
    TableStyle,
    TextStyle,
)
from .image_builder import ImageBuilder
from .list_builder import ListBuilder
from .paragraph_builder import ParagraphBuilder
from .table_builder import TableBuilder

if TYPE_CHECKING:
    from ..writing_docs import DocumentSession


class DocumentBuilder:
    """Facade orchestrating the structure-specific builders for one session.

    Each ``add_*`` forwards to the builder that owns that block type
    (``paragraphs``, ``lists``, ``tables`` or ``images``); the sub-builders are
    public attributes so callers can target one directly. Page breaks carry no
    structure-specific validation, so the facade appends them itself.
    """

    def __init__(self, session: DocumentSession) -> None:
        self._session = session
        self.paragraphs = ParagraphBuilder(session)
        self.lists = ListBuilder(session)
        self.tables = TableBuilder(session)
        self.images = ImageBuilder(session)

    def add_heading(
        self,
        text: str,
        level: int = 1,
        *,
        text_style: TextStyle | None = None,
        paragraph_style: ParagraphStyle | None = None,
    ) -> DocumentSession:
        return self.paragraphs.add_heading(
            text,
            level=level,
            text_style=text_style,
            paragraph_style=paragraph_style,
        )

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
        return self.paragraphs.add_paragraph(
            text,
            bold=bold,
            italic=italic,
            alignment=alignment,
            text_style=text_style,
            paragraph_style=paragraph_style,
        )

    def add_hyperlink(
        self,
        text: str,
        url: str,
        *,
        alignment: str = "START",
        text_style: TextStyle | None = None,
        paragraph_style: ParagraphStyle | None = None,
    ) -> DocumentSession:
        return self.paragraphs.add_hyperlink(
            text,
            url,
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
        return self.paragraphs.add_linked_paragraph(
            runs,
            alignment=alignment,
            text_style=text_style,
            paragraph_style=paragraph_style,
        )

    def add_table_caption(
        self,
        label: str,
        description: str = "",
        *,
        style: CaptionStyle | None = None,
    ) -> DocumentSession:
        return self.paragraphs.add_table_caption(
            label, description, style=style
        )

    def add_figure_caption(
        self,
        label: str,
        description: str = "",
        *,
        style: CaptionStyle | None = None,
    ) -> DocumentSession:
        return self.paragraphs.add_figure_caption(
            label, description, style=style
        )

    def add_bullet_list(
        self,
        items: Sequence[Any],
        *,
        style: ListStyle | None = None,
    ) -> DocumentSession:
        return self.lists.add_bullet_list(items, style=style)

    def add_numbered_list(
        self,
        items: Sequence[Any],
        *,
        style: ListStyle | None = None,
    ) -> DocumentSession:
        return self.lists.add_numbered_list(items, style=style)

    def add_link_list(
        self,
        items: Sequence[Any],
        *,
        ordered: bool = False,
        style: ListStyle | None = None,
    ) -> DocumentSession:
        return self.lists.add_link_list(
            items, ordered=ordered, style=style
        )

    def add_table(
        self,
        headers: Sequence[str],
        rows: Sequence[Sequence[str]],
        *,
        caption: str | None = None,
        column_widths: Sequence[float] | None = None,
        style: TableStyle | None = None,
        header_rows: int = 1,
        first_column_text_style: TextStyle | None = None,
    ) -> DocumentSession:
        return self.tables.add_table(
            headers,
            rows,
            caption=caption,
            column_widths=column_widths,
            style=style,
            header_rows=header_rows,
            first_column_text_style=first_column_text_style,
        )

    def add_image(
        self,
        path: str,
        name: str | None = None,
        *,
        alt: str = "",
        max_width_pt: float | None = None,
        dpi: float | None = None,
        alignment: str = "CENTER",
    ) -> DocumentSession:
        return self.images.add_image(
            path,
            name,
            alt=alt,
            max_width_pt=max_width_pt,
            dpi=dpi,
            alignment=alignment,
        )

    def add_page_break(self) -> DocumentSession:
        self._session.blocks.append({"type": "page_break"})
        return self._session


__all__ = [
    "DocumentBuilder",
]
