"""Read Google Sheets through gwscli and convert values to Markdown."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .common import GwscliError, run_gwscli_json


def parse_spreadsheet(payload: Any) -> str:
    """Convert either supported gwscli Sheets response shape to Markdown.

    Accepts a ranged ``values`` response or a full ``content.sheets`` grid
    response. Formatting metadata is ignored; grid cells prefer their formatted
    display value over raw typed values. A full response with no sheets raises
    rather than returning empty output.
    """
    if not isinstance(payload, Mapping):
        raise GwscliError("Unexpected Sheets response: expected a JSON object.")

    if "values" in payload:
        return _parse_values_response(payload)

    spreadsheet = payload.get("content")
    if not isinstance(spreadsheet, Mapping) or not isinstance(
        spreadsheet.get("sheets"), list
    ):
        raise GwscliError(
            "Unexpected Sheets response: expected 'range' and 'values' or 'content.sheets'."
        )

    properties = spreadsheet.get("properties", {})
    if not isinstance(properties, Mapping):
        raise GwscliError(
            "Unexpected Sheets response: malformed spreadsheet properties."
        )
    title = properties.get("title", "")
    if not isinstance(title, str):
        title = ""
    blocks = [f"# {title.strip()}"] if title.strip() else []

    for sheet in spreadsheet["sheets"]:
        if not isinstance(sheet, Mapping):
            raise GwscliError(
                "Unexpected Sheets response: each sheet must be an object."
            )
        properties = sheet.get("properties", {})
        if not isinstance(properties, Mapping):
            raise GwscliError("Unexpected Sheets response: malformed sheet properties.")
        sheet_title = properties.get("title", "")
        if not isinstance(sheet_title, str):
            sheet_title = ""
        data = sheet.get("data", [])
        if not isinstance(data, list):
            raise GwscliError("Unexpected Sheets response: sheet data must be a list.")

        rows: list[list[str]] = []
        for grid in data:
            if not isinstance(grid, Mapping):
                raise GwscliError(
                    "Unexpected Sheets response: grid data must be an object."
                )
            row_data = grid.get("rowData", [])
            if not isinstance(row_data, list):
                raise GwscliError("Unexpected Sheets response: rowData must be a list.")
            for row in row_data:
                if not isinstance(row, Mapping):
                    raise GwscliError(
                        "Unexpected Sheets response: each row must be an object."
                    )
                cells = row.get("values", [])
                if not isinstance(cells, list):
                    raise GwscliError(
                        "Unexpected Sheets response: row values must be a list."
                    )
                rows.append([_grid_cell_value(cell) for cell in cells])

        table = _render_table(rows)
        if sheet_title.strip():
            blocks.append(f"## {sheet_title.strip()}")
        if table:
            blocks.append(table)

    if not spreadsheet["sheets"]:
        raise GwscliError("Unexpected Sheets response: spreadsheet contains no sheets.")
    return "\n\n".join(blocks).strip()


def read_spreadsheet(
    spreadsheet_id: str,
    range_name: str | None = None,
    *,
    timeout: float = 30,
    executable: str | None = None,
) -> str:
    """Read a Google Sheet by ID, optionally limiting the read to a range.

    Without a range the wrapper requests a full spreadsheet with grid data;
    with one it uses the lighter values endpoint. Both are read-only gwscli
    calls.
    """
    if not isinstance(spreadsheet_id, str) or not spreadsheet_id.strip():
        raise GwscliError("spreadsheet_id must be a non-empty string.")
    if range_name is not None and (
        not isinstance(range_name, str) or not range_name.strip()
    ):
        raise GwscliError("range_name must be a non-empty string when provided.")

    if range_name is None:
        arguments = [
            "sheets",
            "get_spreadsheet",
            "--spreadsheetId",
            spreadsheet_id,
            "--includeGridData=true",
        ]
        operation = "Sheets read"
    else:
        arguments = [
            "sheets",
            "get_values",
            "--spreadsheetId",
            spreadsheet_id,
            "--range",
            range_name,
        ]
        operation = "Sheets values read"

    payload = run_gwscli_json(
        arguments,
        operation=operation,
        timeout=timeout,
        executable=executable,
    )
    return parse_spreadsheet(payload)


def _parse_values_response(payload: Mapping[str, Any]) -> str:
    """Render a ranged Sheets ``range``/``values`` response as one table."""
    values = payload.get("values")
    if not isinstance(values, list) or not all(isinstance(row, list) for row in values):
        raise GwscliError(
            "Unexpected Sheets response: 'values' must be a list of rows."
        )
    if "range" not in payload:
        raise GwscliError("Unexpected Sheets response: missing 'range'.")
    range_label = payload.get("range", "")
    if not isinstance(range_label, str):
        raise GwscliError("Unexpected Sheets response: 'range' must be a string.")
    rows = [[_plain_value(value) for value in row] for row in values]
    table = _render_table(rows)
    blocks = [f"# {range_label.strip()}"] if range_label.strip() else []
    if table:
        blocks.append(table)
    return "\n\n".join(blocks).strip()


def _grid_cell_value(cell: Any) -> str:
    """Extract display text from a grid cell, preferring the formatted value."""
    if not isinstance(cell, Mapping):
        raise GwscliError(
            "Unexpected Sheets response: each grid cell must be an object."
        )
    if "formattedValue" in cell:
        return _plain_value(cell["formattedValue"])
    for key in ("effectiveValue", "userEnteredValue"):
        value = cell.get(key)
        if isinstance(value, Mapping):
            for value_key in (
                "stringValue",
                "numberValue",
                "boolValue",
                "formulaValue",
            ):
                if value_key in value:
                    return _plain_value(value[value_key])
    return ""


def _plain_value(value: Any) -> str:
    """Normalize line endings and escape Markdown table cell characters."""
    if value is None:
        return ""
    if isinstance(value, (str, int, float, bool)):
        normalized = str(value).replace("\r\n", "\n").replace("\r", "\n")
        return normalized.replace("\n", "<br>").replace("|", "\\|")
    raise GwscliError("Unexpected Sheets response: cell values must be scalar values.")


def _render_table(rows: list[list[str]]) -> str:
    """Render rows as a Markdown table, padding short rows to the widest one."""
    if not rows:
        return ""
    column_count = max((len(row) for row in rows), default=0)
    if not column_count:
        return ""
    padded_rows = [row + [""] * (column_count - len(row)) for row in rows]
    header = f"| {' | '.join(padded_rows[0])} |"
    separator = f"| {' | '.join('---' for _ in range(column_count))} |"
    body = [f"| {' | '.join(row)} |" for row in padded_rows[1:]]
    return "\n".join([header, separator, *body])


__all__ = ["parse_spreadsheet", "read_spreadsheet"]
