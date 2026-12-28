"""Read Google Docs through gwscli and convert their content to Markdown."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from .annotations import (
    collect_comment_anchors,
    collect_suggestion_ranges,
    parse_comment_threads,
    parse_suggestion_threads,
    place_annotations,
    render_callout,
)
from .common import GwscliError, run_gwscli_json

APPENDIX_HEADING = "## Comments and suggestions outside the rendered text"


@dataclass(frozen=True)
class _RenderedBlock:
    text: str
    start: int | None
    end: int | None
    tab_id: str | None
    is_table: bool = False


@dataclass(frozen=True)
class _TabSection:
    title: str
    tab_id: str | None
    elements: list[Any]
    document_tab: Mapping[str, Any]


def _document_from_payload(payload: Any) -> Mapping[str, Any]:
    if not isinstance(payload, Mapping):
        raise GwscliError("Unexpected Docs response: expected a JSON object.")

    document = payload.get("content")
    if not isinstance(document, Mapping):
        raise GwscliError("Unexpected Docs response: missing object at 'content'.")
    return document


def _tab_sections_from_document(document: Mapping[str, Any]) -> list[_TabSection]:
    tabs = document.get("tabs")
    tab_sections: list[_TabSection] = []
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
            tab_id = properties.get("tabId")
            if not isinstance(tab_id, str) or not tab_id:
                tab_id = None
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
            tab_sections.append(
                _TabSection(
                    title=tab_title,
                    tab_id=tab_id,
                    elements=body["content"],
                    document_tab=document_tab,
                )
            )
    else:
        body = document.get("body")
        if not isinstance(body, Mapping) or not isinstance(body.get("content"), list):
            raise GwscliError(
                "Unexpected Docs response: missing tabs and legacy 'body.content'."
            )
        tab_sections.append(
            _TabSection(
                title="",
                tab_id=None,
                elements=body["content"],
                document_tab={"body": {"content": body["content"]}},
            )
        )
    return tab_sections


def parse_document(
    payload: Any,
    *,
    include_comments: bool = False,
    include_suggestions: bool = False,
) -> str:
    """Convert a gwscli Docs response object to Markdown."""
    document = _document_from_payload(payload)

    title = document.get("title")
    if not isinstance(title, str):
        title = ""

    tab_sections = _tab_sections_from_document(document)

    rendered_tabs = [
        (tab_section, _render_elements(tab_section.elements, tab_section.tab_id))
        for tab_section in tab_sections
    ]
    show_tab_titles = len(rendered_tabs) > 1

    if include_comments or include_suggestions:
        comment_threads = parse_comment_threads(document, include_comments)
        suggestion_threads = parse_suggestion_threads(
            document, include_suggestions
        )
        anchors = collect_comment_anchors(
            [
                (tab_section.tab_id, tab_section.document_tab.get("commentAnchors"))
                for tab_section, _ in rendered_tabs
            ]
        )
        suggestion_ranges = collect_suggestion_ranges(
            [
                (tab_section.tab_id, tab_section.document_tab)
                for tab_section, _ in rendered_tabs
            ],
            {thread.suggestion_id for thread in suggestion_threads},
        )
        assignments, appendix = place_annotations(
            comment_threads,
            suggestion_threads,
            anchors,
            suggestion_ranges,
            [
                (tab_section.tab_id, blocks)
                for tab_section, blocks in rendered_tabs
            ],
        )
        sections: list[str] = []
        if title.strip():
            sections.append(f"# {title.strip()}")
        for tab_index, (tab_section, blocks) in enumerate(rendered_tabs):
            if show_tab_titles and tab_section.title.strip():
                sections.append(f"## {tab_section.title.strip()}")
            for block_index, block in enumerate(blocks):
                sections.append(block.text)
                for placed in assignments.get((tab_index, block_index), ()):
                    sections.append(
                        render_callout(
                            placed.thread,
                            include_quote=placed.include_quote,
                        )
                    )
        if appendix:
            sections.append(APPENDIX_HEADING)
            for placed in appendix:
                tab_title = None
                if placed.tab_index is not None:
                    tab_title = rendered_tabs[placed.tab_index][0].title
                sections.append(
                    render_callout(
                        placed.thread,
                        include_quote=True,
                        tab_title=tab_title,
                    )
                )
        return "\n\n".join(section for section in sections if section).strip()

    sections = []
    if title.strip():
        sections.append(f"# {title.strip()}")
    for tab_section, blocks in rendered_tabs:
        if show_tab_titles and tab_section.title.strip():
            sections.append(f"## {tab_section.title.strip()}")
        sections.extend(block.text for block in blocks)
    return "\n\n".join(section for section in sections if section).strip()


def _read_docs_payload(
    document_id: str,
    *,
    include_comments: bool,
    include_suggestions: bool,
    timeout: float,
    executable: str | None,
) -> Any:
    if not isinstance(document_id, str) or not document_id.strip():
        raise GwscliError("document_id must be a non-empty string.")
    arguments = ["docs", "read_doc", "--documentId", document_id]
    if include_comments or include_suggestions:
        arguments.append("--commentsIncluded")
    return run_gwscli_json(
        arguments,
        operation="Docs read",
        timeout=timeout,
        executable=executable,
    )


def read_document(
    document_id: str,
    *,
    include_comments: bool = False,
    include_suggestions: bool = False,
    timeout: float = 30,
    executable: str | None = None,
) -> str:
    """Read one Google Doc by ID and return its Markdown."""
    payload = _read_docs_payload(
        document_id,
        include_comments=include_comments,
        include_suggestions=include_suggestions,
        timeout=timeout,
        executable=executable,
    )
    return parse_document(
        payload,
        include_comments=include_comments,
        include_suggestions=include_suggestions,
    )


def read_document_raw(
    document_id: str,
    *,
    include_comments: bool = False,
    include_suggestions: bool = False,
    timeout: float = 30,
    executable: str | None = None,
) -> dict[str, Any]:
    """Read one Google Doc by ID and return the raw Docs document resource."""
    payload = _read_docs_payload(
        document_id,
        include_comments=include_comments,
        include_suggestions=include_suggestions,
        timeout=timeout,
        executable=executable,
    )
    document = _document_from_payload(payload)
    _tab_sections_from_document(document)
    return document


def parse_document_links(payload: Any) -> list[dict[str, Any]]:
    """Extract inline links from a gwscli Docs response in document order."""
    document = _document_from_payload(payload)
    tab_sections = _tab_sections_from_document(document)
    links: list[dict[str, Any]] = []
    for tab_section in tab_sections:
        _collect_tab_links(tab_section, links)
    return links


def extract_document_links(
    document_id: str,
    *,
    timeout: float = 30,
    executable: str | None = None,
) -> list[dict[str, Any]]:
    """Read one Google Doc by ID and return its inline links."""
    document = read_document_raw(
        document_id,
        timeout=timeout,
        executable=executable,
    )
    return parse_document_links({"content": document})


def _is_heading_paragraph(paragraph: Any) -> bool:
    if not isinstance(paragraph, Mapping):
        return False
    style = paragraph.get("paragraphStyle")
    if not isinstance(style, Mapping):
        return False
    named_style = style.get("namedStyleType")
    return isinstance(named_style, str) and named_style.startswith("HEADING_")


def _paragraph_elements(paragraph: Any) -> list[Any]:
    if not isinstance(paragraph, Mapping):
        raise GwscliError("Unexpected Docs response: paragraph must be an object.")
    elements = paragraph.get("elements", [])
    if not isinstance(elements, list):
        raise GwscliError(
            "Unexpected Docs response: paragraph elements must be a list."
        )
    return elements


def _paragraph_plain_text(paragraph: Any) -> str:
    parts: list[str] = []
    for element in _paragraph_elements(paragraph):
        if not isinstance(element, Mapping):
            raise GwscliError(
                "Unexpected Docs response: paragraph element must be an object."
            )
        text_run = element.get("textRun")
        if isinstance(text_run, Mapping) and isinstance(text_run.get("content"), str):
            parts.append(text_run["content"])
    return "".join(parts).rstrip("\n")


def _link_url(text_run: Mapping[str, Any]) -> str | None:
    text_style = text_run.get("textStyle")
    if not isinstance(text_style, Mapping):
        return None
    link = text_style.get("link")
    if not isinstance(link, Mapping):
        return None
    url = link.get("url")
    if not isinstance(url, str) or not url:
        return None
    return url


def _make_link(
    parts: list[str],
    url: str,
    *,
    tab_id: str | None,
    tab_title: str,
    paragraph_index: int,
    heading: str,
    context: str,
) -> dict[str, Any]:
    return {
        "label": "".join(parts).rstrip("\n"),
        "url": url,
        "tab_id": tab_id,
        "tab_title": tab_title,
        "paragraph_index": paragraph_index,
        "heading": heading,
        "context": context,
    }


def _collect_paragraph_links(
    paragraph: Any,
    *,
    tab_id: str | None,
    tab_title: str,
    paragraph_index: int,
    heading: str,
    links: list[dict[str, Any]],
) -> None:
    context = _paragraph_plain_text(paragraph)
    elements = _paragraph_elements(paragraph)
    current_url: str | None = None
    current_parts: list[str] = []
    for element in elements:
        if not isinstance(element, Mapping):
            raise GwscliError(
                "Unexpected Docs response: paragraph element must be an object."
            )
        text_run = element.get("textRun")
        content: str | None = None
        url: str | None = None
        if isinstance(text_run, Mapping) and isinstance(text_run.get("content"), str):
            content = text_run["content"]
            url = _link_url(text_run)
        if content is None or url is None:
            if current_url is not None:
                links.append(
                    _make_link(
                        current_parts,
                        current_url,
                        tab_id=tab_id,
                        tab_title=tab_title,
                        paragraph_index=paragraph_index,
                        heading=heading,
                        context=context,
                    )
                )
                current_url = None
                current_parts = []
            continue
        if current_url == url:
            current_parts.append(content)
        else:
            if current_url is not None:
                links.append(
                    _make_link(
                        current_parts,
                        current_url,
                        tab_id=tab_id,
                        tab_title=tab_title,
                        paragraph_index=paragraph_index,
                        heading=heading,
                        context=context,
                    )
                )
            current_url = url
            current_parts = [content]
    if current_url is not None:
        links.append(
            _make_link(
                current_parts,
                current_url,
                tab_id=tab_id,
                tab_title=tab_title,
                paragraph_index=paragraph_index,
                heading=heading,
                context=context,
            )
        )


def _collect_tab_links(tab_section: _TabSection, links: list[dict[str, Any]]) -> None:
    heading = ""
    for element_index, element in enumerate(tab_section.elements):
        if not isinstance(element, Mapping):
            raise GwscliError(
                "Unexpected Docs body structure: each element must be an object."
            )
        if "paragraph" in element:
            paragraph = element["paragraph"]
            if _is_heading_paragraph(paragraph):
                heading = _paragraph_plain_text(paragraph)
            _collect_paragraph_links(
                paragraph,
                tab_id=tab_section.tab_id,
                tab_title=tab_section.title,
                paragraph_index=element_index,
                heading=heading,
                links=links,
            )
        elif "table" in element:
            _collect_table_links(
                element["table"],
                tab_id=tab_section.tab_id,
                tab_title=tab_section.title,
                paragraph_index=element_index,
                heading=heading,
                links=links,
            )
        elif "tableOfContents" in element:
            table_of_contents = element["tableOfContents"]
            if not isinstance(table_of_contents, Mapping) or not isinstance(
                table_of_contents.get("content", []), list
            ):
                raise GwscliError(
                    "Unexpected Docs response: malformed table of contents."
                )
            _collect_content_links(
                table_of_contents.get("content", []),
                tab_id=tab_section.tab_id,
                tab_title=tab_section.title,
                paragraph_index=element_index,
                heading=heading,
                links=links,
            )


def _collect_table_links(
    table: Any,
    *,
    tab_id: str | None,
    tab_title: str,
    paragraph_index: int,
    heading: str,
    links: list[dict[str, Any]],
) -> None:
    if not isinstance(table, Mapping) or not isinstance(table.get("tableRows"), list):
        raise GwscliError("Unexpected Docs response: malformed table.")
    for row in table["tableRows"]:
        if not isinstance(row, Mapping) or not isinstance(row.get("tableCells"), list):
            raise GwscliError("Unexpected Docs response: malformed table row.")
        for cell in row["tableCells"]:
            if not isinstance(cell, Mapping):
                raise GwscliError("Unexpected Docs response: malformed table cell.")
            content = cell.get("content", [])
            if not isinstance(content, list):
                raise GwscliError(
                    "Unexpected Docs response: table cell content must be a list."
                )
            _collect_content_links(
                content,
                tab_id=tab_id,
                tab_title=tab_title,
                paragraph_index=paragraph_index,
                heading=heading,
                links=links,
            )


def _collect_content_links(
    elements: list[Any],
    *,
    tab_id: str | None,
    tab_title: str,
    paragraph_index: int,
    heading: str,
    links: list[dict[str, Any]],
) -> None:
    for element in elements:
        if not isinstance(element, Mapping):
            raise GwscliError(
                "Unexpected Docs body structure: each element must be an object."
            )
        if "paragraph" in element:
            _collect_paragraph_links(
                element["paragraph"],
                tab_id=tab_id,
                tab_title=tab_title,
                paragraph_index=paragraph_index,
                heading=heading,
                links=links,
            )
        elif "table" in element:
            _collect_table_links(
                element["table"],
                tab_id=tab_id,
                tab_title=tab_title,
                paragraph_index=paragraph_index,
                heading=heading,
                links=links,
            )
        elif "tableOfContents" in element:
            nested = element["tableOfContents"]
            if not isinstance(nested, Mapping) or not isinstance(
                nested.get("content", []), list
            ):
                raise GwscliError(
                    "Unexpected Docs response: malformed table of contents."
                )
            _collect_content_links(
                nested.get("content", []),
                tab_id=tab_id,
                tab_title=tab_title,
                paragraph_index=paragraph_index,
                heading=heading,
                links=links,
            )


def _render_elements(
    elements: list[Any], tab_id: str | None
) -> list[_RenderedBlock]:
    blocks: list[_RenderedBlock] = []
    for element in elements:
        if not isinstance(element, Mapping):
            raise GwscliError(
                "Unexpected Docs body structure: each element must be an object."
            )
        start, end = _element_span(element)
        if "paragraph" in element:
            text = _render_paragraph(element["paragraph"])
            is_table = False
        elif "table" in element:
            text = _render_table(element["table"], tab_id)
            is_table = True
        elif "tableOfContents" in element:
            table_of_contents = element["tableOfContents"]
            if not isinstance(table_of_contents, Mapping) or not isinstance(
                table_of_contents.get("content", []), list
            ):
                raise GwscliError(
                    "Unexpected Docs response: malformed table of contents."
                )
            blocks.extend(
                _render_elements(table_of_contents.get("content", []), tab_id)
            )
            continue
        elif "sectionBreak" in element:
            continue
        else:
            element_keys = [
                key for key in element if key not in {"startIndex", "endIndex"}
            ]
            if not element_keys:
                continue
            text = f"[Unsupported document element: {element_keys[0]}]"
            is_table = False
        if text:
            blocks.append(
                _RenderedBlock(
                    text=text,
                    start=start,
                    end=end,
                    tab_id=tab_id,
                    is_table=is_table,
                )
            )
    return blocks


def _element_span(
    element: Mapping[str, Any],
) -> tuple[int | None, int | None]:
    return (_optional_int(element.get("startIndex")), _optional_int(element.get("endIndex")))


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


def _render_table(table: Any, tab_id: str | None) -> str:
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
            cell_blocks = _render_elements(content, tab_id)
            cell_text = "<br>".join(
                block.text.replace("\n", "<br>") for block in cell_blocks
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


def _optional_int(value: Any) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return None


__all__ = [
    "extract_document_links",
    "parse_document",
    "parse_document_links",
    "read_document",
    "read_document_raw",
]
