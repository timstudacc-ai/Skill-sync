"""Table block authoring (TableBuilder service)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from ..reading_docs import GwscliError
from ..styles import TableStyle, TextStyle

if TYPE_CHECKING:
    from ..writing_docs import DocumentSession


def _check_style(value: Any, expected: type, name: str) -> None:
    """Reject style arguments of the wrong value-object type."""
    if value is not None and not isinstance(value, expected):
        raise GwscliError(
            f"{name} must be a {expected.__name__} or None."
        )


class TableBuilder:
    """Assembles table blocks."""

    def __init__(self, session: DocumentSession) -> None:
        self._session = session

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
        """Append a table block with optional header row, widths, and styles.

        ``header_rows=0`` creates a headerless table: ``headers`` must be empty
        and every row (including the first) is treated as body content.
        ``first_column_text_style`` merges onto first-column text runs.
        """
        if (
            not isinstance(header_rows, int)
            or isinstance(header_rows, bool)
            or header_rows not in (0, 1)
        ):
            raise GwscliError("header_rows must be 0 or 1.")
        if not isinstance(headers, (list, tuple)):
            raise GwscliError("table headers must be a list.")
        if not isinstance(rows, (list, tuple)):
            raise GwscliError("table rows must be a list of row lists.")
        if header_rows == 1:
            if not headers:
                raise GwscliError("table headers must be a non-empty list.")
            if any(not isinstance(cell, str) for cell in headers):
                raise GwscliError("table headers must be strings.")
            width = len(headers)
        else:
            if headers:
                raise GwscliError(
                    "table headers must be empty when header_rows is 0."
                )
            if not rows:
                raise GwscliError(
                    "table rows must be a non-empty list when header_rows is 0."
                )
            first_row = rows[0]
            if not isinstance(first_row, (list, tuple)):
                raise GwscliError("table rows must be a list of row lists.")
            width = len(first_row)
            if width == 0:
                raise GwscliError("table rows must have at least one cell.")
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
        _check_style(style, TableStyle, "style")
        _check_style(
            first_column_text_style,
            TextStyle,
            "first_column_text_style",
        )
        block: dict[str, Any] = {
            "type": "table",
            "headers": list(headers),
            "rows": [list(row) for row in rows],
            "caption": caption,
            "column_widths": (
                list(column_widths) if column_widths is not None else None
            ),
        }
        if header_rows != 1:
            block["header_rows"] = header_rows
        if style is not None:
            block["style"] = style
        if first_column_text_style is not None:
            block["first_column_text_style"] = first_column_text_style
        self._session.blocks.append(block)
        return self._session


__all__ = [
    "TableBuilder",
]
