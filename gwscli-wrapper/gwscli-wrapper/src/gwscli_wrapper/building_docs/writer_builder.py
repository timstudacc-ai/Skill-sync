"""In-memory block assembly (DocumentBuilder service)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any

from ..reading_docs import GwscliError
from ..rendering_docs import ListWriter
from ..writer_common import VALID_ALIGNMENTS
from .hyperlink_builder import HyperlinkBuilder
from .image_builder import ImageBuilder

if TYPE_CHECKING:
    from ..writing_docs import DocumentSession


class DocumentBuilder:
    """Owns block assembly and validation for one session."""

    def __init__(self, session: DocumentSession) -> None:
        self._session = session
        self._lists = ListWriter()
        self._images = ImageBuilder(session)
        self._hyperlinks = HyperlinkBuilder()

    def add_heading(self, text: str, level: int = 1) -> DocumentSession:
        if not isinstance(text, str) or not text.strip():
            raise GwscliError("heading text must be a non-empty string.")
        if not isinstance(level, int) or level not in (1, 2, 3, 4, 5, 6):
            raise GwscliError("heading level must be an integer from 1 to 6.")
        self._session.blocks.append({"type": "heading", "text": text, "level": level})
        return self._session

    def add_paragraph(
        self,
        text: str,
        *,
        bold: bool = False,
        italic: bool = False,
        alignment: str = "JUSTIFIED",
    ) -> DocumentSession:
        if not isinstance(text, str) or not text:
            raise GwscliError("paragraph text must be a non-empty string.")
        if not isinstance(alignment, str) or alignment.upper() not in VALID_ALIGNMENTS:
            raise GwscliError(
                f"alignment must be one of {', '.join(VALID_ALIGNMENTS)}."
            )
        self._session.blocks.append(
            {
                "type": "paragraph",
                "text": text,
                "bold": bool(bold),
                "italic": bool(italic),
                "alignment": alignment.upper(),
            }
        )
        return self._session

    def add_hyperlink(
        self,
        text: str,
        url: str,
        *,
        alignment: str = "START",
    ) -> DocumentSession:
        runs = [self._hyperlinks.build_run(text, url)]
        return self._add_hyperlink_paragraph(runs, alignment)

    def add_linked_paragraph(
        self,
        runs: Sequence[Any],
        *,
        alignment: str = "JUSTIFIED",
    ) -> DocumentSession:
        normalized = self._hyperlinks.build_runs(runs)
        return self._add_hyperlink_paragraph(normalized, alignment)

    def _add_hyperlink_paragraph(
        self,
        runs: Sequence[Mapping[str, Any]],
        alignment: str,
    ) -> DocumentSession:
        if not isinstance(alignment, str) or alignment.upper() not in VALID_ALIGNMENTS:
            raise GwscliError(
                f"alignment must be one of {', '.join(VALID_ALIGNMENTS)}."
            )
        self._session.blocks.append(
            {
                "type": "hyperlink_paragraph",
                "runs": list(runs),
                "alignment": alignment.upper(),
            }
        )
        return self._session

    def _add_caption(self, kind: str, label: str, description: str = "") -> DocumentSession:
        if not isinstance(label, str) or not label.strip():
            raise GwscliError("caption label must be a non-empty string.")
        if not isinstance(description, str):
            raise GwscliError("caption description must be a string.")
        self._session.blocks.append(
            {"type": kind, "label": label, "description": description}
        )
        return self._session

    def add_table_caption(
        self, label: str, description: str = ""
    ) -> DocumentSession:
        return self._add_caption("table_caption", label, description)

    def add_figure_caption(
        self, label: str, description: str = ""
    ) -> DocumentSession:
        return self._add_caption("figure_caption", label, description)

    def add_bullet_list(self, items: Sequence[Any]) -> DocumentSession:
        self._session.blocks.append(
            {"type": "bullet_list", "items": self._lists.normalize_items(items, ordered=False)}
        )
        return self._session

    def add_numbered_list(self, items: Sequence[Any]) -> DocumentSession:
        self._session.blocks.append(
            {"type": "numbered_list", "items": self._lists.normalize_items(items, ordered=True)}
        )
        return self._session

    def add_link_list(
        self,
        items: Sequence[Any],
        *,
        ordered: bool = False,
    ) -> DocumentSession:
        if not isinstance(items, (list, tuple)) or not items:
            raise GwscliError("link list items must be a non-empty list.")
        normalized = [{"runs": self._hyperlinks.build_runs(item)} for item in items]
        self._session.blocks.append(
            {"type": "hyperlink_list", "ordered": bool(ordered), "items": normalized}
        )
        return self._session

    def add_table(
        self,
        headers: Sequence[str],
        rows: Sequence[Sequence[str]],
        *,
        caption: str | None = None,
        column_widths: Sequence[float] | None = None,
    ) -> DocumentSession:
        if not isinstance(headers, (list, tuple)) or not headers:
            raise GwscliError("table headers must be a non-empty list.")
        if any(not isinstance(cell, str) for cell in headers):
            raise GwscliError("table headers must be strings.")
        if not isinstance(rows, (list, tuple)):
            raise GwscliError("table rows must be a list of row lists.")
        width = len(headers)
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != width:
                raise GwscliError(
                    "every table row must have the same number of cells as headers."
                )
            if any(not isinstance(cell, str) for cell in row):
                raise GwscliError("table cells must be strings.")
        if caption is not None and not isinstance(caption, str):
            raise GwscliError("table caption must be a string when provided.")
        if column_widths is not None:
            if not isinstance(column_widths, (list, tuple)) or len(column_widths) != width:
                raise GwscliError(
                    "column_widths must list one positive width per column."
                )
            if any(not isinstance(value, (int, float)) or value <= 0 for value in column_widths):
                raise GwscliError("column widths must be positive numbers.")
        self._session.blocks.append(
            {
                "type": "table",
                "headers": list(headers),
                "rows": [list(row) for row in rows],
                "caption": caption,
                "column_widths": list(column_widths) if column_widths is not None else None,
            }
        )
        return self._session

    def add_glossary_table(self, entries: Sequence[Any]) -> DocumentSession:
        if not isinstance(entries, (list, tuple)) or not entries:
            raise GwscliError("glossary entries must be a non-empty list.")
        normalized: list[list[str]] = []
        for entry in entries:
            if isinstance(entry, Mapping):
                term = entry.get("term", "")
                definition = entry.get("definition", "")
            elif isinstance(entry, (list, tuple)) and len(entry) == 2:
                term, definition = entry
            else:
                raise GwscliError(
                    "glossary entries must be (term, definition) tuples."
                )
            if not isinstance(term, str) or not isinstance(definition, str):
                raise GwscliError("glossary term and definition must be strings.")
            normalized.append([term, definition])
        self._session.blocks.append({"type": "glossary_table", "entries": normalized})
        return self._session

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
        return self._images.add_image(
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
