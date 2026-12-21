"""Table feature module (TableWriter service)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..reading_docs import GwscliError
from ..writer_common import (
    BLACK_RGB,
    HEADER_FILL,
    _tab_kwargs,
    _utf16_len,
)


class TableWriter:
    """Stateless service compiling table structure, fill, and style requests."""

    def structure_insert(
        self,
        block: Mapping[str, Any],
        location: Mapping[str, Any],
    ) -> list[dict[str, Any]]:
        kind = block.get("type")
        if kind == "table":
            return [
                {
                    "insertTable": {
                        "location": dict(location),
                        "rows": 1 + len(block["rows"]),
                        "columns": len(block["headers"]),
                    }
                }
            ]
        if kind == "glossary_table":
            return [
                {
                    "insertTable": {
                        "location": dict(location),
                        "rows": len(block["entries"]),
                        "columns": 2,
                    }
                }
            ]
        return []

    def compile_fill(
        self,
        table_element: Mapping[str, Any],
        block: Mapping[str, Any],
        table_fill: list[dict[str, Any]],
        table_styles: list[dict[str, Any]],
        *,
        tab_id: str | None,
        usable_width_pt: float | None,
    ) -> None:
        table = table_element.get("table")
        table_start = table_element.get("startIndex")
        if not isinstance(table, Mapping) or not isinstance(table_start, int):
            raise GwscliError("Read-back table is missing its start location.")
        grid = self._cell_paragraph_ranges(table)
        tab_kwargs = _tab_kwargs(tab_id)
        table_start_location = {"index": table_start, **tab_kwargs}

        if block.get("type") == "table":
            headers = block["headers"]
            rows = block["rows"]
            if len(grid) != 1 + len(rows) or any(len(cells) != len(headers) for cells in grid):
                raise GwscliError("Read-back table dimensions do not match the request.")
            values = [headers, *rows]
            for row_index, (cell_ranges, values_row) in enumerate(zip(grid, values)):
                for col_index, ((start, _end), value) in enumerate(zip(cell_ranges, values_row)):
                    if value:
                        table_fill.append(
                            {
                                "insertText": {
                                    "location": {"index": start, **tab_kwargs},
                                    "text": value,
                                }
                            }
                        )
                    if row_index == 0 and _utf16_len(value) > 0:
                        table_styles.append(
                            {
                                "updateTextStyle": {
                                    "range": {
                                        "startIndex": start,
                                        "endIndex": start + _utf16_len(value),
                                        **tab_kwargs,
                                    },
                                    "textStyle": {"bold": True},
                                    "fields": "bold",
                                }
                            }
                        )
            for row_index, cell_ranges in enumerate(grid):
                for col_index, (start, end) in enumerate(cell_ranges):
                    cell_ref = {
                        "tableCellLocation": {
                            "tableStartLocation": dict(table_start_location),
                            "rowIndex": row_index,
                            "columnIndex": col_index,
                        },
                        "rowSpan": 1,
                        "columnSpan": 1,
                    }
                    cell_style: dict[str, Any] = {
                        "borderTop": self._opaque_border(0.5),
                        "borderBottom": self._opaque_border(0.5),
                        "borderLeft": self._opaque_border(0.5),
                        "borderRight": self._opaque_border(0.5),
                    }
                    fields = "borderTop,borderBottom,borderLeft,borderRight"
                    if row_index == 0:
                        cell_style["backgroundColor"] = {
                            "color": {"rgbColor": dict(HEADER_FILL)}
                        }
                        fields += ",backgroundColor"
                    table_styles.append(
                        {
                            "updateTableCellStyle": {
                                "tableRange": cell_ref,
                                "tableCellStyle": cell_style,
                                "fields": fields,
                            }
                        }
                    )
                    table_styles.append(
                        {
                            "updateParagraphStyle": {
                                "range": {
                                    "startIndex": start,
                                    "endIndex": end,
                                    **tab_kwargs,
                                },
                                "paragraphStyle": {
                                    "alignment": "START",
                                    "indentStart": {"magnitude": 0, "unit": "PT"},
                                    "indentFirstLine": {"magnitude": 0, "unit": "PT"},
                                    "spaceAbove": {"magnitude": 0, "unit": "PT"},
                                    "spaceBelow": {"magnitude": 0, "unit": "PT"},
                                },
                                "fields": (
                                    "alignment,indentStart,indentFirstLine,"
                                    "spaceAbove,spaceBelow"
                                ),
                            }
                        }
                    )
            widths = block.get("column_widths")
            if widths is None and usable_width_pt:
                per_column = float(usable_width_pt) / len(headers)
                widths = [per_column] * len(headers)
            if widths is not None:
                for col_index, value in enumerate(widths):
                    table_styles.append(
                        {
                            "updateTableColumnProperties": {
                                "tableStartLocation": dict(table_start_location),
                                "columnIndices": [col_index],
                                "tableColumnProperties": {
                                    "width": {"magnitude": float(value), "unit": "PT"},
                                    "widthType": "FIXED_WIDTH",
                                },
                                "fields": "width,widthType",
                            }
                        }
                    )
            table_styles.append(
                {
                    "pinTableHeaderRows": {
                        "tableStartLocation": dict(table_start_location),
                        "pinnedHeaderRowsCount": 1,
                    }
                }
            )
        else:
            entries = block["entries"]
            if len(grid) != len(entries) or any(len(cells) != 2 for cells in grid):
                raise GwscliError("Read-back glossary dimensions do not match.")
            for row_index, (cell_ranges, (term, definition)) in enumerate(zip(grid, entries)):
                for col_index, ((start, _end), value) in enumerate(zip(cell_ranges, (term, definition))):
                    if value:
                        table_fill.append(
                            {
                                "insertText": {
                                    "location": {"index": start, **tab_kwargs},
                                    "text": value,
                                }
                            }
                        )
                    if col_index == 0 and _utf16_len(value) > 0:
                        table_styles.append(
                            {
                                "updateTextStyle": {
                                    "range": {
                                        "startIndex": start,
                                        "endIndex": start + _utf16_len(value),
                                        **tab_kwargs,
                                    },
                                    "textStyle": {"bold": True},
                                    "fields": "bold",
                                }
                            }
                        )
                for col_index, (start, end) in enumerate(cell_ranges):
                    zero = {
                        "color": {"color": {"rgbColor": dict(BLACK_RGB)}},
                        "width": {"magnitude": 0, "unit": "PT"},
                        "dashStyle": "SOLID",
                    }
                    table_styles.append(
                        {
                            "updateTableCellStyle": {
                                "tableRange": {
                                    "tableCellLocation": {
                                        "tableStartLocation": dict(table_start_location),
                                        "rowIndex": row_index,
                                        "columnIndex": col_index,
                                    },
                                    "rowSpan": 1,
                                    "columnSpan": 1,
                                },
                                "tableCellStyle": {
                                    "borderTop": dict(zero),
                                    "borderBottom": dict(zero),
                                    "borderLeft": dict(zero),
                                    "borderRight": dict(zero),
                                },
                                "fields": "borderTop,borderBottom,borderLeft,borderRight",
                            }
                        }
                    )
                    table_styles.append(
                        {
                            "updateParagraphStyle": {
                                "range": {"startIndex": start, "endIndex": end, **tab_kwargs},
                                "paragraphStyle": {
                                    "alignment": "START",
                                    "indentStart": {"magnitude": 0, "unit": "PT"},
                                    "indentFirstLine": {"magnitude": 0, "unit": "PT"},
                                },
                                "fields": "alignment,indentStart,indentFirstLine",
                            }
                        }
                    )

    @staticmethod
    def _cell_paragraph_ranges(table: Mapping[str, Any]) -> list[list[tuple[int, int]]]:
        grid: list[list[tuple[int, int]]] = []
        for row in table.get("tableRows", []) or []:
            if not isinstance(row, Mapping):
                continue
            cells: list[tuple[int, int]] = []
            for cell in row.get("tableCells", []) or []:
                if not isinstance(cell, Mapping):
                    continue
                content = cell.get("content", []) or []
                paragraph_range: tuple[int, int] | None = None
                for element in content:
                    if isinstance(element, Mapping) and "paragraph" in element:
                        start = element.get("startIndex")
                        end = element.get("endIndex")
                        if isinstance(start, int) and isinstance(end, int):
                            paragraph_range = (start, max(start, end - 1))
                            break
                if paragraph_range is None:
                    raise GwscliError(
                        "Read-back table cell is missing a paragraph range."
                    )
                cells.append(paragraph_range)
            grid.append(cells)
        return grid

    @staticmethod
    def _opaque_border(width_pt: float) -> dict[str, Any]:
        return {
            "color": {"color": {"rgbColor": dict(BLACK_RGB)}},
            "width": {"magnitude": width_pt, "unit": "PT"},
            "dashStyle": "SOLID",
        }


__all__ = [
    "TableWriter",
]
