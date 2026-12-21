"""In-memory block assembly (DocumentBuilder facade)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from .image_builder import ImageBuilder
from .list_builder import ListBuilder
from .paragraph_builder import ParagraphBuilder
from .table_builder import TableBuilder

if TYPE_CHECKING:
    from ..writing_docs import DocumentSession


class DocumentBuilder:
    """Facade orchestrating the structure-specific builders for one session."""

    def __init__(self, session: DocumentSession) -> None:
        self._session = session
        self.paragraphs = ParagraphBuilder(session)
        self.lists = ListBuilder(session)
        self.tables = TableBuilder(session)
        self.images = ImageBuilder(session)

    def add_heading(self, text: str, level: int = 1) -> DocumentSession:
        return self.paragraphs.add_heading(text, level=level)

    def add_paragraph(
        self,
        text: str,
        *,
        bold: bool = False,
        italic: bool = False,
        alignment: str = "JUSTIFIED",
    ) -> DocumentSession:
        return self.paragraphs.add_paragraph(
            text,
            bold=bold,
            italic=italic,
            alignment=alignment,
        )

    def add_hyperlink(
        self,
        text: str,
        url: str,
        *,
        alignment: str = "START",
    ) -> DocumentSession:
        return self.paragraphs.add_hyperlink(text, url, alignment=alignment)

    def add_linked_paragraph(
        self,
        runs: Sequence[Any],
        *,
        alignment: str = "JUSTIFIED",
    ) -> DocumentSession:
        return self.paragraphs.add_linked_paragraph(runs, alignment=alignment)

    def add_table_caption(
        self, label: str, description: str = ""
    ) -> DocumentSession:
        return self.paragraphs.add_table_caption(label, description)

    def add_figure_caption(
        self, label: str, description: str = ""
    ) -> DocumentSession:
        return self.paragraphs.add_figure_caption(label, description)

    def add_bullet_list(self, items: Sequence[Any]) -> DocumentSession:
        return self.lists.add_bullet_list(items)

    def add_numbered_list(self, items: Sequence[Any]) -> DocumentSession:
        return self.lists.add_numbered_list(items)

    def add_link_list(
        self,
        items: Sequence[Any],
        *,
        ordered: bool = False,
    ) -> DocumentSession:
        return self.lists.add_link_list(items, ordered=ordered)

    def add_table(
        self,
        headers: Sequence[str],
        rows: Sequence[Sequence[str]],
        *,
        caption: str | None = None,
        column_widths: Sequence[float] | None = None,
    ) -> DocumentSession:
        return self.tables.add_table(
            headers,
            rows,
            caption=caption,
            column_widths=column_widths,
        )

    def add_glossary_table(self, entries: Sequence[Any]) -> DocumentSession:
        return self.tables.add_glossary_table(entries)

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
