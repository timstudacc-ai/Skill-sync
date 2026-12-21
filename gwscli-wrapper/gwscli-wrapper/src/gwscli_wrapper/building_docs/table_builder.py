"""Table block authoring (TableBuilder service)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any

from ..reading_docs import GwscliError

if TYPE_CHECKING:
    from ..writing_docs import DocumentSession


class TableBuilder:
    """Assembles table and glossary-table blocks."""

    def __init__(self, session: DocumentSession) -> None:
        self._session = session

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
                    "every table row must have the same number of cells "
                    "as headers."
                )
            if any(not isinstance(cell, str) for cell in row):
                raise GwscliError("table cells must be strings.")
        if caption is not None and not isinstance(caption, str):
            raise GwscliError("table caption must be a string when provided.")
        if column_widths is not None:
            if (
                not isinstance(column_widths, (list, tuple))
                or len(column_widths) != width
            ):
                raise GwscliError(
                    "column_widths must list one positive width per column."
                )
            if any(
                not isinstance(value, (int, float)) or value <= 0
                for value in column_widths
            ):
                raise GwscliError("column widths must be positive numbers.")
        self._session.blocks.append(
            {
                "type": "table",
                "headers": list(headers),
                "rows": [list(row) for row in rows],
                "caption": caption,
                "column_widths": (
                    list(column_widths) if column_widths is not None else None
                ),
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
                raise GwscliError(
                    "glossary term and definition must be strings."
                )
            normalized.append([term, definition])
        self._session.blocks.append(
            {"type": "glossary_table", "entries": normalized}
        )
        return self._session


__all__ = [
    "TableBuilder",
]
