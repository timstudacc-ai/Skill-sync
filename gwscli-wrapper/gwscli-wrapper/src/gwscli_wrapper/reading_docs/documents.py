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
    """One Markdown block plus the Docs indices needed to place annotations.

    ``start``/``end`` are API indices in UTF-16 code units, not Python string
    lengths. ``is_table`` marks collapsed tables whose anchors attach after
    the whole block.
    """

    text: str
    start: int | None
    end: int | None
    tab_id: str | None
    is_table: bool = False


@dataclass(frozen=True)
class _TabSection:
    """One tab's body content together with its comment anchors."""

    title: str
    tab_id: str | None
    elements: list[Any]
    document_tab: Mapping[str, Any]


def _document_from_payload(payload: Any) -> Mapping[str, Any]:
    """Unwrap the ``content`` object from a gwscli Docs response."""
    if not isinstance(payload, Mapping):
        raise GwscliError("Unexpected Docs response: expected a JSON object.")

    document = payload.get("content")
    if not isinstance(document, Mapping):
        raise GwscliError("Unexpected Docs response: missing object at 'content'.")
    return document


def _tab_sections_from_document(document: Mapping[str, Any]) -> list[_TabSection]:
    """Return every tab section, falling back to the legacy body shape.

    Legacy responses are wrapped in a pseudo-tab with no tab ID so downstream
    rendering can use one code path; their missing anchors send annotations to
    the appendix.
    """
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
    """Convert a gwscli Docs response object to Markdown.

    With both flags off, output is unchanged from the plain reader. Enabling
    either flag renders matching annotation threads as blockquote callouts
    after the last overlapping block and moves unplaceable threads to a
    generated appendix. Suggestion markers in the body text are left intact.
    """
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
    """Fetch a Docs response; either annotation flag turns on gwscli's single flag."""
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
    """Read one Google Doc by ID and return its Markdown.

    ``include_comments`` and ``include_suggestions`` independently select which
    annotation types render; both are read-only and default to off.
    """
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


def _link_url(text_run: Mapping[str, Any]) -> str | None:
    """Return a usable link URL from a text run, or ``None`` for plain text."""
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


def _markdown_link(label: str, url: str) -> str:
    """Escape the label so a bracket cannot terminate the Markdown link early."""
    escaped_label = label.replace("\\", "\\\\").replace("]", "\\]")
    return f"[{escaped_label}]({url})"


def _render_elements(
    elements: list[Any], tab_id: str | None
) -> list[_RenderedBlock]:
    """Render body elements into blocks carrying each element's API span.

    Tables collapse into a single block with the table span; ToC children are
    rendered recursively and keep their own spans. Unsupported elements emit a
    neutral placeholder instead of being dropped silently.
    """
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
    """Return the element's start/end API indices when both are valid integers."""
    return (_optional_int(element.get("startIndex")), _optional_int(element.get("endIndex")))


def _render_paragraph(paragraph: Any) -> str:
    """Render one paragraph, merging contiguous runs that share a link URL.

    Trailing newlines inside a linked run stay outside the Markdown link
    because Docs keeps the paragraph terminator in the last run's content.
    """
    if not isinstance(paragraph, Mapping):
        raise GwscliError("Unexpected Docs response: paragraph must be an object.")
    elements = paragraph.get("elements", [])
    if not isinstance(elements, list):
        raise GwscliError(
            "Unexpected Docs response: paragraph elements must be a list."
        )

    text_parts: list[str] = []
    pending_url: str | None = None
    pending_parts: list[str] = []

    def flush_link() -> None:
        nonlocal pending_url, pending_parts
        if pending_url is None:
            return
        label = "".join(pending_parts)
        trailing_newlines = len(label) - len(label.rstrip("\n"))
        label = label.rstrip("\n")
        if label:
            text_parts.append(_markdown_link(label, pending_url))
        if trailing_newlines:
            text_parts.append("\n" * trailing_newlines)
        pending_url = None
        pending_parts = []

    for element in elements:
        if not isinstance(element, Mapping):
            raise GwscliError(
                "Unexpected Docs response: paragraph element must be an object."
            )
        text_run = element.get("textRun")
        if isinstance(text_run, Mapping) and isinstance(text_run.get("content"), str):
            url = _link_url(text_run)
            if url is None:
                flush_link()
                text_parts.append(text_run["content"])
            else:
                if pending_url is not None and pending_url != url:
                    flush_link()
                pending_url = url
                pending_parts.append(text_run["content"])
            continue
        flush_link()
        keys = [key for key in element if key not in {"startIndex", "endIndex"}]
        if keys:
            text_parts.append(f"[Unsupported paragraph element: {keys[0]}]")
    flush_link()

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
    """Render a Docs table as a pipe table, padding ragged rows to equal width."""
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
    """Accept only real integers; booleans are not valid Docs indices."""
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return None


__all__ = [
    "parse_document",
    "read_document",
]
