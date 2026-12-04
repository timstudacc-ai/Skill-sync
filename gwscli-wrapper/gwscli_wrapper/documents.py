"""Read Google Docs through gwscli and convert their content to Markdown."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .common import GwscliError, run_gwscli_json


def parse_document(payload: Any) -> str:
    """Convert a gwscli Docs response object to plain-content Markdown."""
    if not isinstance(payload, Mapping):
        raise GwscliError("Unexpected Docs response: expected a JSON object.")

    document = payload.get("content")
    if not isinstance(document, Mapping):
        raise GwscliError("Unexpected Docs response: missing object at 'content'.")

    title = document.get("title")
    if not isinstance(title, str):
        title = ""

    tabs = document.get("tabs")
    tab_sections: list[tuple[str, list[Any]]] = []
    if isinstance(tabs, list) and tabs:
        for tab in tabs:
            if not isinstance(tab, Mapping):
                raise GwscliError(
                    "Unexpected Docs response: each tab must be an object."
                )
            properties = tab.get("tabProperties", {})
            if not isinstance(properties, Mapping):
                properties = {}
            tab_title = properties.get("title", "")
            if not isinstance(tab_title, str):
                tab_title = ""
            document_tab = tab.get("documentTab")
            body = (
                document_tab.get("body") if isinstance(document_tab, Mapping) else None
            )
            if not isinstance(body, Mapping) or not isinstance(
                body.get("content"), list
            ):
                raise GwscliError(
                    "Unexpected Docs response: tab is missing 'documentTab.body.content'."
                )
            tab_sections.append((tab_title, body["content"]))
    else:
        body = document.get("body")
        if not isinstance(body, Mapping) or not isinstance(body.get("content"), list):
            raise GwscliError(
                "Unexpected Docs response: missing tabs and legacy 'body.content'."
            )
        tab_sections.append(("", body["content"]))

    blocks: list[str] = []
    if title.strip():
        blocks.append(f"# {title.strip()}")

    show_tab_titles = len(tab_sections) > 1
    for tab_title, elements in tab_sections:
        if show_tab_titles and tab_title.strip():
            blocks.append(f"## {tab_title.strip()}")
        blocks.extend(_render_elements(elements))

    return "\n\n".join(block for block in blocks if block).strip()


def read_document(
    document_id: str,
    *,
    timeout: float = 30,
    executable: str | None = None,
) -> str:
    """Read one Google Doc by ID and return its plain-content Markdown."""
    if not isinstance(document_id, str) or not document_id.strip():
        raise GwscliError("document_id must be a non-empty string.")
    payload = run_gwscli_json(
        ["docs", "read_doc", "--documentId", document_id],
        operation="Docs read",
        timeout=timeout,
        executable=executable,
    )
    return parse_document(payload)


def _render_elements(elements: list[Any]) -> list[str]:
    blocks: list[str] = []
    for element in elements:
        if not isinstance(element, Mapping):
            raise GwscliError(
                "Unexpected Docs body structure: each element must be an object."
            )
        if "paragraph" in element:
            block = _render_paragraph(element["paragraph"])
        elif "table" in element:
            block = _render_table(element["table"])
        elif "tableOfContents" in element:
            table_of_contents = element["tableOfContents"]
            if not isinstance(table_of_contents, Mapping) or not isinstance(
                table_of_contents.get("content", []), list
            ):
                raise GwscliError(
                    "Unexpected Docs response: malformed table of contents."
                )
            blocks.extend(_render_elements(table_of_contents.get("content", [])))
            continue
        elif "sectionBreak" in element:
            continue
        else:
            element_keys = [
                key for key in element if key not in {"startIndex", "endIndex"}
            ]
            if not element_keys:
                continue
            block = f"[Unsupported document element: {element_keys[0]}]"
        if block:
            blocks.append(block)
    return blocks


def _render_paragraph(paragraph: Any) -> str:
    if not isinstance(paragraph, Mapping):
        raise GwscliError("Unexpected Docs response: paragraph must be an object.")
    elements = paragraph.get("elements", [])
    if not isinstance(elements, list):
        raise GwscliError(
            "Unexpected Docs response: paragraph elements must be a list."
        )

    text_parts: list[str] = []
    for element in elements:
        if not isinstance(element, Mapping):
            raise GwscliError(
                "Unexpected Docs response: paragraph element must be an object."
            )
        text_run = element.get("textRun")
        if isinstance(text_run, Mapping) and isinstance(text_run.get("content"), str):
            text_parts.append(text_run["content"])
            continue
        keys = [key for key in element if key not in {"startIndex", "endIndex"}]
        if keys:
            text_parts.append(f"[Unsupported paragraph element: {keys[0]}]")

    text = "".join(text_parts).rstrip("\n")
    if not text:
        return ""
    bullet = paragraph.get("bullet")
    if isinstance(bullet, Mapping):
        nesting_level = bullet.get("nestingLevel", 0)
        if not isinstance(nesting_level, int) or nesting_level < 0:
            nesting_level = 0
        text = f"{'  ' * nesting_level}- {text}"
    return text


def _render_table(table: Any) -> str:
    if not isinstance(table, Mapping) or not isinstance(table.get("tableRows"), list):
        raise GwscliError("Unexpected Docs response: malformed table.")

    rows: list[list[str]] = []
    for row in table["tableRows"]:
        if not isinstance(row, Mapping) or not isinstance(row.get("tableCells"), list):
            raise GwscliError("Unexpected Docs response: malformed table row.")
        cells: list[str] = []
        for cell in row["tableCells"]:
            if not isinstance(cell, Mapping):
                raise GwscliError("Unexpected Docs response: malformed table cell.")
            content = cell.get("content", [])
            if not isinstance(content, list):
                raise GwscliError(
                    "Unexpected Docs response: table cell content must be a list."
                )
            cell_blocks = _render_elements(content)
            cell_text = "<br>".join(
                block.replace("\n", "<br>") for block in cell_blocks
            )
            cells.append(cell_text.replace("|", "\\|").strip())

        rows.append(cells)

    column_count = max((len(row) for row in rows), default=0)
    if not rows or not column_count:
        return ""
    rows = [row + [""] * (column_count - len(row)) for row in rows]
    header = f"| {' | '.join(rows[0])} |"
    separator = f"| {' | '.join('---' for _ in range(column_count))} |"
    body = [f"| {' | '.join(row)} |" for row in rows[1:]]
    return "\n".join([header, separator, *body])


__all__ = ["parse_document", "read_document"]
