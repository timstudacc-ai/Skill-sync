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
from .style_renderer import (
    merge_paragraph_style,
    merge_table_cell_style,
    merge_text_style,
)


class TableWriter:
    """Stateless service compiling table structure, fill, and style requests."""

    def structure_insert(
        self,
        block: Mapping[str, Any],
        location: Mapping[str, Any],
    ) -> list[dict[str, Any]]:
        """Build the empty ``insertTable`` request sized for this block."""
        if block.get("type") != "table":
            return []
        header_rows = self._header_rows(block)
        if header_rows == 1:
            rows = 1 + len(block["rows"])
            columns = len(block["headers"])
        else:
            rows = len(block["rows"])
            columns = len(block["rows"][0]) if block["rows"] else 0
        return [
            {
                "insertTable": {
                    "location": dict(location),
                    "rows": rows,
                    "columns": columns,
                }
            }
        ]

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
        """Compile cell text inserts and table/cell/paragraph style requests.

        Mutates ``table_fill`` and ``table_styles`` in place; the caller orders
        inserts highest index first so earlier insertions cannot shift later
        cell targets. Column widths default to an even split of the usable page
        width when the block gives no explicit widths.
        """
        if block.get("type") != "table":
            return
        table = table_element.get("table")
        table_start = table_element.get("startIndex")
        if not isinstance(table, Mapping) or not isinstance(table_start, int):
            raise GwscliError("Read-back table is missing its start location.")
        grid = self._cell_paragraph_ranges(table)
        tab_kwargs = _tab_kwargs(tab_id)
        table_start_location = {"index": table_start, **tab_kwargs}
        style = block.get("style")
        header_rows = self._header_rows(block)
        headers = block["headers"]
        rows = block["rows"]
        if header_rows == 1:
            values = [headers, *rows]
            width = len(headers)
        else:
            values = list(rows)
            width = len(rows[0]) if rows else 0
        if len(grid) != len(values) or any(
            len(cells) != width for cells in grid
        ):
            raise GwscliError(
                "Read-back table dimensions do not match the request."
            )
        header_text_style = (
            style.header_text_style if style is not None else None
        )
        body_text_style = (
            style.body_text_style if style is not None else None
        )
        first_column_text_style = block.get("first_column_text_style")
        for row_index, (cell_ranges, values_row) in enumerate(zip(grid, values)):
            is_header = header_rows == 1 and row_index == 0
            for col_index, ((start, _end), value) in enumerate(
                zip(cell_ranges, values_row)
            ):
                if value:
                    table_fill.append(
                        {
                            "insertText": {
                                "location": {
                                    "index": start,
                                    **tab_kwargs,
                                },
                                "text": value,
                            }
                        }
                    )
                if _utf16_len(value) > 0:
                    if is_header:
                        text_style, fields = merge_text_style(
                            {"bold": True},
                            ["bold"],
                            header_text_style,
                        )
                    else:
                        text_style, fields = merge_text_style(
                            {}, [], body_text_style
                        )
                    if col_index == 0 and first_column_text_style is not None:
                        text_style, fields = merge_text_style(
                            text_style,
                            fields,
                            first_column_text_style,
                        )
                    if fields:
                        table_styles.append(
                            {
                                "updateTextStyle": {
                                    "range": {
                                        "startIndex": start,
                                        "endIndex": start + _utf16_len(value),
                                        **tab_kwargs,
                                    },
                                    "textStyle": text_style,
                                    "fields": ",".join(fields),
                                }
                            }
                        )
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
                if is_header:
                    base_cell_style: dict[str, Any] = {
                        "borderTop": self._opaque_border(0.5),
                        "borderBottom": self._opaque_border(0.5),
                        "borderLeft": self._opaque_border(0.5),
                        "borderRight": self._opaque_border(0.5),
                        "backgroundColor": {
                            "color": {"rgbColor": dict(HEADER_FILL)}
                        },
                    }
                    base_cell_fields = [
                        "borderTop",
                        "borderBottom",
                        "borderLeft",
                        "borderRight",
                        "backgroundColor",
                    ]
                    cell_override = (
                        style.header_cell_style if style is not None else None
                    )
                else:
                    base_cell_style = {
                        "borderTop": self._opaque_border(0.5),
                        "borderBottom": self._opaque_border(0.5),
                        "borderLeft": self._opaque_border(0.5),
                        "borderRight": self._opaque_border(0.5),
                    }
                    base_cell_fields = [
                        "borderTop",
                        "borderBottom",
                        "borderLeft",
                        "borderRight",
                    ]
                    cell_override = (
                        style.body_cell_style if style is not None else None
                    )
                cell_style, cell_fields = merge_table_cell_style(
                    base_cell_style, base_cell_fields, cell_override
                )
                table_styles.append(
                    {
                        "updateTableCellStyle": {
                            "tableRange": cell_ref,
                            "tableCellStyle": cell_style,
                            "fields": ",".join(cell_fields),
                        }
                    }
                )
                base_paragraph_style: dict[str, Any] = {
                    "alignment": "START",
                    "indentStart": {"magnitude": 0, "unit": "PT"},
                    "indentFirstLine": {"magnitude": 0, "unit": "PT"},
                    "spaceAbove": {"magnitude": 0, "unit": "PT"},
                    "spaceBelow": {"magnitude": 0, "unit": "PT"},
                }
                base_paragraph_fields = [
                    "alignment",
                    "indentStart",
                    "indentFirstLine",
                    "spaceAbove",
                    "spaceBelow",
                ]
                if is_header:
                    paragraph_override = (
                        style.header_paragraph_style
                        if style is not None
                        else None
                    )
                else:
                    paragraph_override = (
                        style.body_paragraph_style
                        if style is not None
                        else None
                    )
                paragraph_style, paragraph_fields = merge_paragraph_style(
                    base_paragraph_style,
                    base_paragraph_fields,
                    paragraph_override,
                )
                table_styles.append(
                    {
                        "updateParagraphStyle": {
                            "range": {
                                "startIndex": start,
                                "endIndex": end,
                                **tab_kwargs,
                            },
                            "paragraphStyle": paragraph_style,
                            "fields": ",".join(paragraph_fields),
                        }
                    }
                )
        if header_rows == 1 and (
            style is not None and style.header_row_min_height is not None
        ):
            table_styles.append(
                {
                    "updateTableRowStyle": {
                        "tableStartLocation": dict(table_start_location),
                        "rowIndices": [0],
                        "tableRowStyle": {
                            "minRowHeight": {
                                "magnitude": style.header_row_min_height,
                                "unit": "PT",
                            }
                        },
                        "fields": "minRowHeight",
                    }
                }
            )
        widths = block.get("column_widths")
        if widths is None and usable_width_pt:
            per_column = float(usable_width_pt) / width
            widths = [per_column] * width
        if widths is not None:
            for col_index, value in enumerate(widths):
                table_styles.append(
                    {
                        "updateTableColumnProperties": {
                            "tableStartLocation": dict(table_start_location),
                            "columnIndices": [col_index],
                            "tableColumnProperties": {
                                "width": {
                                    "magnitude": float(value),
                                    "unit": "PT",
                                },
                                "widthType": "FIXED_WIDTH",
                            },
                            "fields": "width,widthType",
                        }
                    }
                )
        if header_rows == 1 and (
            style is None or style.pin_header_row is not False
        ):
            table_styles.append(
                {
                    "pinTableHeaderRows": {
                        "tableStartLocation": dict(table_start_location),
                        "pinnedHeaderRowsCount": 1,
                    }
                }
            )

    @staticmethod
    def _header_rows(block: Mapping[str, Any]) -> int:
        """Return 0 or 1 header rows; legacy blocks with no key default to 1."""
        header_rows = block.get("header_rows", 1)
        if header_rows not in (0, 1) or isinstance(header_rows, bool):
            raise GwscliError("header_rows must be 0 or 1.")
        return header_rows

    @staticmethod
    def _cell_paragraph_ranges(
        table: Mapping[str, Any]
    ) -> list[list[tuple[int, int]]]:
        """Extract each cell's first-paragraph text range from a read-back table.

        Every newly inserted Docs cell contains one paragraph; its range is the
        insertion target for cell text and styles. A missing paragraph means the
        read-back shape diverged and is a hard error.
        """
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
        """Return a solid black border; default table borders stay visible."""
        return {
            "color": {"color": {"rgbColor": dict(BLACK_RGB)}},
            "width": {"magnitude": width_pt, "unit": "PT"},
            "dashStyle": "SOLID",
        }


__all__ = [
    "TableWriter",
]
