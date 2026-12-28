"""Formatted in-place writer for existing Google Docs.

This module is independent from the read-only Markdown path in
``documents.py``. It targets an existing native Google Doc by ID and
regenerates everything from section 1 onward through
``gwscli docs update_doc`` batch requests.

Calling pattern::

    doc = DocumentSession.open(document_id)
    doc.builder.add_heading("1 Introduction", level=1)
    doc.builder.add_paragraph("Body text.")
    doc.save()
    doc.verify()

Most builder methods only append in-memory blocks. The one exception is
``add_image``, which uploads the file to Drive and shares it at authoring
time; the image block it appends already carries the resolved URI. Only
``save()`` performs the Docs delete/insert/format writes. No function in
this module invokes ``gwscli auth login``.
"""

from __future__ import annotations

import argparse
import copy
import difflib
import importlib.util
import json
import shutil
import subprocess
import sys
from collections.abc import Mapping, Sequence
from typing import Any

from ..building_docs.writer_builder import DocumentBuilder
from ..cli_runner import auth_guidance as _auth_guidance
from ..cli_runner import is_auth_message as _is_auth_message
from ..confirmation import ALLOW_ONCE_INPUT
from ..reading_docs.annotations import (
    collect_comment_anchors,
    parse_comment_threads,
)
from ..reading_docs.common import GwscliError, run_gwscli_json
from ..verification_docs.writer_verifier import DocumentVerifier
from ..writer_common import (
    _caption_full_text,
    _hyperlink_runs_text,
    _paragraph_text,
    _segment_end,
)


class DocumentSession:
    """In-memory session for one existing Google Doc."""

    def __init__(
        self,
        document_id: str,
        *,
        tab_id: str | None,
        start_marker: str | None,
        timeout: float,
        executable: str | None = None,
    ) -> None:
        from ..rendering_docs.writer_renderer import DocumentRenderer

        self.document_id = document_id
        self.tab_id = tab_id
        self.start_marker = start_marker
        self.timeout = timeout
        self.executable = executable
        self.revision_id: str | None = None
        self.source_snapshot: dict[str, Any] | None = None
        self.last_snapshot: dict[str, Any] | None = None
        self.regen_element_pos: int | None = None
        self.regen_start_index: int | None = None
        self.front_element_count: int = 0
        self.usable_width_pt: float | None = None
        self.blocks: list[dict[str, Any]] = []
        self.saved_revision_id: str | None = None
        self.tracked_comments: list[dict[str, Any]] = []
        self.orphaned_comments: list[dict[str, Any]] = []
        self.renderer = DocumentRenderer(self)
        self.builder = DocumentBuilder(self)

    def __repr__(self) -> str:
        return (
            f"DocumentSession(document_id={self.document_id!r}, "
            f"blocks={len(self.blocks)})"
        )

    @classmethod
    def open(
        cls,
        document_id: str,
        *,
        start_marker: str | None = None,
        tab_id: str | None = None,
        timeout: float = 30,
        executable: str | None = None,
    ) -> DocumentSession:
        """Open an existing Google Doc for formatted regeneration (read-only step)."""
        if not isinstance(document_id, str) or not document_id.strip():
            raise GwscliError("document_id must be a non-empty string.")
        if timeout <= 0:
            raise GwscliError("timeout must be greater than zero.")
        if start_marker is not None and (
            not isinstance(start_marker, str) or not start_marker.strip()
        ):
            raise GwscliError("start_marker must be a non-empty string when provided.")
        if tab_id is not None and (not isinstance(tab_id, str) or not tab_id.strip()):
            raise GwscliError("tab_id must be a non-empty string when provided.")

        payload = _fetch_resource(document_id, timeout=timeout, executable=executable)
        if isinstance(payload, Mapping) and payload.get("isError"):
            raise GwscliError(f"gwscli Docs read reported an error: {payload!r}.")
        if not isinstance(payload, Mapping) or not isinstance(
            payload.get("content"), Mapping
        ):
            raise GwscliError("Unexpected Docs response: missing object at 'content'.")
        resource = payload["content"]
        resolved_tab_id, document_tab = _resolve_tab_resource(resource, tab_id)
        body = document_tab.get("body")
        elements = body.get("content") if isinstance(body, Mapping) else None
        if not isinstance(elements, list) or not elements:
            raise GwscliError("Unexpected Docs response: body content is empty.")
        pos, start_index = _resolve_regen_point(elements, start_marker)

        session = cls(
            document_id,
            tab_id=resolved_tab_id,
            start_marker=start_marker,
            timeout=timeout,
            executable=executable,
        )
        revision = resource.get("revisionId")
        session.revision_id = revision if isinstance(revision, str) else None
        session.source_snapshot = copy.deepcopy(dict(resource))
        session.last_snapshot = copy.deepcopy(dict(resource))
        session.regen_element_pos = pos
        session.regen_start_index = start_index
        session.front_element_count = pos
        session.usable_width_pt = _usable_width(document_tab)
        return session

    def _refresh(
        self, *, resolve_marker: bool = True, include_comments: bool = False
    ) -> tuple[Mapping[str, Any], list[Any], int, int]:
        payload = _fetch_resource(
            self.document_id,
            timeout=self.timeout,
            executable=self.executable,
            include_comments=include_comments,
        )
        if not isinstance(payload, Mapping) or not isinstance(
            payload.get("content"), Mapping
        ):
            raise GwscliError("Unexpected Docs response: missing object at 'content'.")
        resource = payload["content"]
        _tab_id, document_tab = _resolve_tab_resource(resource, self.tab_id)
        elements = document_tab.get("body", {}).get("content")
        if not isinstance(elements, list):
            raise GwscliError("Unexpected Docs response: body content is missing.")
        revision = resource.get("revisionId")
        self.revision_id = revision if isinstance(revision, str) else self.revision_id
        self.last_snapshot = copy.deepcopy(dict(resource))
        self.usable_width_pt = _usable_width(document_tab) or self.usable_width_pt
        if not resolve_marker:
            pos = self.regen_element_pos
            start = self.regen_start_index
            if pos is None or start is None:
                raise GwscliError(
                    "Regeneration point is unknown; open the document before saving."
                )
            return resource, elements, pos, start
        pos, start = _resolve_regen_point(elements, self.start_marker)
        self.regen_element_pos = pos
        self.regen_start_index = start
        return resource, elements, pos, start

    def save(self) -> dict[str, Any]:
        """Regenerate the document body from section 1 onward in place."""
        if not self.blocks:
            raise GwscliError("No report blocks were added; nothing to save.")

        resource, elements, pos, marker_index = self._refresh(
            include_comments=True
        )
        self.tracked_comments = _tracked_body_comments(
            resource, self.tab_id, marker_index, elements
        )
        self.orphaned_comments = []
        revision_id = _resource_revision(resource)
        delete_requests = self.renderer.compile_delete(elements, pos, marker_index)
        insert_requests = self.renderer.compile_insert(marker_index)
        _run_update(
            self,
            [*delete_requests, *insert_requests],
            operation="Docs update",
            revision_id=revision_id,
        )

        resource_after_insert, elements_after_insert, pos_after_insert, _ = (
            self._refresh(resolve_marker=False, include_comments=True)
        )
        revision_after_insert = _resource_revision(resource_after_insert)
        style_requests, table_fill = self.renderer.compile_formatting(
            elements_after_insert, pos_after_insert
        )
        if table_fill:
            _run_update(
                self,
                table_fill,
                operation="Docs update",
                revision_id=revision_after_insert,
            )
            resource_after_fill, elements_after_fill, pos_after_fill, _ = (
                self._refresh(resolve_marker=False, include_comments=True)
            )
            revision_after_fill = _resource_revision(resource_after_fill)
            style_requests, _ = self.renderer.compile_formatting(
                elements_after_fill, pos_after_fill
            )
            _run_update(
                self,
                style_requests,
                operation="Docs update",
                revision_id=revision_after_fill,
            )
        else:
            _run_update(
                self,
                style_requests,
                operation="Docs update",
                revision_id=revision_after_insert,
            )

        final_payload = _fetch_resource(
            self.document_id,
            timeout=self.timeout,
            executable=self.executable,
            include_comments=True,
        )
        if isinstance(final_payload, Mapping) and isinstance(
            final_payload.get("content"), Mapping
        ):
            self.last_snapshot = copy.deepcopy(dict(final_payload["content"]))
            final_revision = final_payload["content"].get("revisionId")
            if isinstance(final_revision, str):
                self.saved_revision_id = final_revision
                self.revision_id = final_revision
            self.orphaned_comments = _orphaned_comments(
                final_payload["content"], self.tab_id, self.tracked_comments
            )
        result: dict[str, Any] = {
            "document_id": self.document_id,
            "revision_id": self.saved_revision_id,
            "orphaned_comments": self.orphaned_comments,
        }
        if self.orphaned_comments:
            count = len(self.orphaned_comments)
            result["comment_warning"] = (
                f"{count} body-anchored comment(s) were orphaned by body "
                "regeneration and moved outside the rendered text; re-anchor "
                "them manually in Google Docs."
            )
        return result

    def verify(self) -> dict[str, bool]:
        return DocumentVerifier(self).run()

    def drift_report(self) -> list[str]:
        payload = _fetch_resource(
            self.document_id,
            timeout=self.timeout,
            executable=self.executable,
        )
        if isinstance(payload, Mapping) and payload.get("isError"):
            raise GwscliError(f"gwscli Docs read reported an error: {payload!r}.")
        if not isinstance(payload, Mapping) or not isinstance(
            payload.get("content"), Mapping
        ):
            raise GwscliError("Unexpected Docs response: missing object at 'content'.")
        return _content_drift(
            payload["content"], self.tab_id, self.start_marker, self.blocks
        )


def _tracked_body_comments(
    resource: Mapping[str, Any],
    tab_id: str | None,
    marker_index: int,
    elements: list[Any],
) -> list[dict[str, Any]]:
    _resolved_id, document_tab = _resolve_tab_resource(resource, tab_id)
    anchors = collect_comment_anchors(
        [(tab_id, document_tab.get("commentAnchors"))]
    )
    if not anchors:
        return []
    segment_end = _segment_end(elements)
    tracked: list[dict[str, Any]] = []
    for thread in parse_comment_threads(resource, True):
        if not thread.anchor_id:
            continue
        ranges = anchors.get(thread.anchor_id, ())
        if not any(
            _range_overlaps_region(doc_range, marker_index, segment_end)
            for doc_range in ranges
        ):
            continue
        tracked.append(
            {
                "comment_id": thread.comment_id,
                "anchor_id": thread.anchor_id,
                "author": thread.author,
                "content": thread.content,
                "quote": thread.quote,
                "status": thread.status,
            }
        )
    return tracked


def _orphaned_comments(
    resource: Mapping[str, Any],
    tab_id: str | None,
    tracked_comments: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    if not tracked_comments:
        return []
    _resolved_id, document_tab = _resolve_tab_resource(resource, tab_id)
    anchors = collect_comment_anchors(
        [(tab_id, document_tab.get("commentAnchors"))]
    )
    spans = _rendered_body_spans(document_tab)
    orphaned: list[dict[str, Any]] = []
    for comment in tracked_comments:
        anchor_id = comment.get("anchor_id")
        ranges = anchors.get(anchor_id, ()) if isinstance(anchor_id, str) else ()
        if any(
            _range_overlaps_spans(doc_range, spans) for doc_range in ranges
        ):
            continue
        entry = {
            "comment_id": comment.get("comment_id", ""),
            "author": comment.get("author", ""),
            "content": comment.get("content", ""),
            "quote": comment.get("quote", ""),
            "status": comment.get("status", ""),
        }
        if isinstance(anchor_id, str) and anchor_id:
            entry["anchor_id"] = anchor_id
        orphaned.append(entry)
    return orphaned


def _range_overlaps_region(
    doc_range: Any, marker_index: int, segment_end: int
) -> bool:
    if doc_range.segment_id:
        return False
    start = doc_range.start_index
    end = doc_range.end_index
    if start is None or end is None:
        return False
    return start < segment_end and end > marker_index


def _range_overlaps_spans(
    doc_range: Any, spans: Sequence[tuple[int, int]]
) -> bool:
    if doc_range.segment_id:
        return False
    start = doc_range.start_index
    end = doc_range.end_index
    if start is None or end is None:
        return False
    return any(
        start < span_end and end > span_start
        for span_start, span_end in spans
    )


def _rendered_body_spans(document_tab: Mapping[str, Any]) -> list[tuple[int, int]]:
    body = document_tab.get("body")
    elements = body.get("content") if isinstance(body, Mapping) else None
    if not isinstance(elements, list):
        return []
    return _rendered_spans(elements)


def _rendered_spans(elements: Sequence[Any]) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    for element in elements:
        if not isinstance(element, Mapping):
            continue
        start = element.get("startIndex")
        end = element.get("endIndex")
        if not isinstance(start, int) or not isinstance(end, int):
            continue
        if "paragraph" in element:
            text = _paragraph_text(element.get("paragraph")).rstrip("\n")
            if text:
                spans.append((start, end))
        elif "table" in element:
            table = element.get("table")
            rows = table.get("tableRows") if isinstance(table, Mapping) else None
            if isinstance(rows, list) and rows:
                spans.append((start, end))
        elif "tableOfContents" in element:
            toc = element.get("tableOfContents")
            nested = toc.get("content") if isinstance(toc, Mapping) else None
            if isinstance(nested, list):
                spans.extend(_rendered_spans(nested))
    return spans


def _resource_revision(resource: Mapping[str, Any] | Any) -> str | None:
    revision = resource.get("revisionId") if isinstance(resource, Mapping) else None
    return revision if isinstance(revision, str) else None


def _resolve_tab_resource(
    resource: Mapping[str, Any], tab_id: str | None
) -> tuple[str | None, Mapping[str, Any]]:
    tabs = resource.get("tabs")
    if isinstance(tabs, list) and tabs:
        usable: list[tuple[str | None, Mapping[str, Any]]] = []
        for tab in tabs:
            if not isinstance(tab, Mapping):
                raise GwscliError(
                    "Unexpected Docs response: each tab must be an object."
                )
            props = tab.get("tabProperties", {})
            if not isinstance(props, Mapping):
                props = {}
            candidate_id = props.get("tabId")
            if candidate_id is not None and not isinstance(candidate_id, str):
                candidate_id = None
            document_tab = tab.get("documentTab")
            if not isinstance(document_tab, Mapping):
                continue
            body = document_tab.get("body")
            if not isinstance(body, Mapping) or not isinstance(
                body.get("content"), list
            ):
                continue
            usable.append((candidate_id, document_tab))
        if tab_id is not None:
            for candidate_id, document_tab in usable:
                if candidate_id == tab_id:
                    return candidate_id, document_tab
            raise GwscliError("Requested tab_id was not found in the document.")
        if len(usable) == 1:
            return usable[0]
        raise GwscliError("Document has multiple tabs; pass an explicit tab_id.")
    body = resource.get("body")
    if not isinstance(body, Mapping) or not isinstance(body.get("content"), list):
        raise GwscliError(
            "Unexpected Docs response: missing tabs and legacy 'body.content'."
        )
    if tab_id is not None:
        raise GwscliError("tab_id was supplied but the document has no tabs.")
    pseudo_tab = {
        "body": body,
        "documentStyle": resource.get("documentStyle", {}),
        "inlineObjects": resource.get("inlineObjects", {}),
    }
    return None, pseudo_tab


def _top_level_text(element: Mapping[str, Any]) -> str:
    paragraph = element.get("paragraph")
    if not isinstance(paragraph, Mapping):
        return ""
    return _paragraph_text(paragraph)


def _resolve_regen_point(
    elements: list[Any],
    start_marker: str | None,
) -> tuple[int, int]:
    if start_marker is not None:
        if not start_marker.strip():
            raise GwscliError("start_marker must be a non-empty string.")
        for pos, element in enumerate(elements):
            if not isinstance(element, Mapping) or "paragraph" not in element:
                continue
            text = _top_level_text(element).strip()
            if text.startswith(start_marker):
                start = element.get("startIndex")
                if not isinstance(start, int):
                    raise GwscliError(
                        "Document structure is missing startIndex; "
                        "cannot resolve regeneration point."
                    )
                return pos, start
        raise GwscliError(
            f"start_marker {start_marker!r} was not found in a top-level "
            "body paragraph."
        )
    for pos, element in enumerate(elements):
        if not isinstance(element, Mapping) or "paragraph" not in element:
            continue
        paragraph = element["paragraph"]
        style = (
            paragraph.get("paragraphStyle", {})
            if isinstance(paragraph, Mapping)
            else {}
        )
        named = style.get("namedStyleType") if isinstance(style, Mapping) else None
        if named == "HEADING_1":
            start = element.get("startIndex")
            if not isinstance(start, int):
                raise GwscliError(
                    "Document structure is missing startIndex; "
                    "cannot resolve regeneration point."
                )
            return pos, start
    raise GwscliError(
        "No top-level HEADING_1 paragraph found; pass start_marker explicitly."
    )


def _content_drift(
    resource: Mapping[str, Any],
    tab_id: str | None,
    start_marker: str | None,
    blocks: Sequence[Mapping[str, Any]],
) -> list[str]:
    _resolved_id, document_tab = _resolve_tab_resource(resource, tab_id)
    body = document_tab.get("body")
    elements = body.get("content") if isinstance(body, Mapping) else None
    if not isinstance(elements, list):
        raise GwscliError("Unexpected Docs response: body content is missing.")
    pos, _start = _resolve_regen_point(elements, start_marker)
    live_lines = _live_content_lines(elements[pos:])
    script_lines = _block_content_lines(blocks)
    return list(
        difflib.unified_diff(
            live_lines,
            script_lines,
            fromfile="live document",
            tofile="script content",
            lineterm="",
        )
    )


def _heading_level(named: Any) -> int | None:
    if isinstance(named, str) and named.startswith("HEADING_"):
        try:
            level = int(named.split("_", 1)[1])
        except (IndexError, ValueError):
            return None
        if 1 <= level <= 6:
            return level
    return None


def _table_row_line(cells: Sequence[str]) -> str:
    return "| " + " | ".join(cells) + " |"


def _cell_text(cell: Any) -> str:
    if not isinstance(cell, Mapping):
        return ""
    parts: list[str] = []
    for item in cell.get("content", []) or []:
        if not isinstance(item, Mapping):
            continue
        paragraph = item.get("paragraph")
        if isinstance(paragraph, Mapping):
            text = _paragraph_text(paragraph).rstrip("\n")
            if text:
                parts.append(text)
    return " ".join(parts)


def _live_content_lines(elements: Sequence[Any]) -> list[str]:
    lines: list[str] = []
    for element in elements:
        if not isinstance(element, Mapping):
            continue
        if "sectionBreak" in element:
            continue
        paragraph = element.get("paragraph")
        if isinstance(paragraph, Mapping):
            text = _paragraph_text(paragraph).rstrip("\n")
            if not text.strip():
                continue
            if "bullet" in paragraph:
                lines.append(f"- {text}")
                continue
            style = paragraph.get("paragraphStyle")
            named = style.get("namedStyleType") if isinstance(style, Mapping) else None
            level = _heading_level(named)
            if level is not None:
                lines.append(f"{'#' * level} {text}")
            else:
                lines.append(text)
            continue
        table = element.get("table")
        if isinstance(table, Mapping):
            rows = table.get("tableRows")
            if isinstance(rows, list):
                for row in rows:
                    if not isinstance(row, Mapping):
                        continue
                    cells = [
                        _cell_text(cell)
                        for cell in row.get("tableCells", []) or []
                    ]
                    lines.append(_table_row_line(cells))
    return lines


def _block_content_lines(blocks: Sequence[Mapping[str, Any]]) -> list[str]:
    lines: list[str] = []
    for block in blocks:
        if not isinstance(block, Mapping):
            continue
        kind = block.get("type")
        if kind == "heading":
            level = block.get("level", 1)
            prefix = "#" * level if isinstance(level, int) and 1 <= level <= 6 else "#"
            lines.append(f"{prefix} {block.get('text', '')}")
        elif kind == "paragraph":
            lines.append(str(block.get("text", "")))
        elif kind == "hyperlink_paragraph":
            lines.append(_hyperlink_runs_text(block.get("runs")))
        elif kind in ("bullet_list", "numbered_list"):
            for item in block.get("items", []) or []:
                if not isinstance(item, Mapping):
                    continue
                text = str(item.get("text", "")) + str(item.get("suffix") or "")
                lines.append(f"- {text}")
        elif kind == "hyperlink_list":
            for item in block.get("items", []) or []:
                if not isinstance(item, Mapping):
                    continue
                lines.append(f"- {_hyperlink_runs_text(item.get('runs'))}")
        elif kind in ("table_caption", "figure_caption"):
            lines.append(_caption_full_text(block))
        elif kind == "table":
            rows: list[Sequence[Any]] = []
            headers = block.get("headers")
            if isinstance(headers, (list, tuple)):
                rows.append(headers)
            body_rows = block.get("rows")
            if isinstance(body_rows, (list, tuple)):
                rows.extend(body_rows)
            for row in rows:
                if isinstance(row, (list, tuple)):
                    lines.append(_table_row_line([str(cell) for cell in row]))
    return lines


def _usable_width(document_tab: Mapping[str, Any]) -> float | None:
    style = document_tab.get("documentStyle")
    if not isinstance(style, Mapping):
        return None
    try:
        page = style.get("pageSize", {}) or {}
        width = page.get("width", {}) or {}
        page_width = width.get("magnitude")
        margins = [
            (style.get(key, {}) or {}).get("magnitude")
            for key in ("marginLeft", "marginRight")
        ]
        if not isinstance(page_width, (int, float)):
            return None
        left, right = margins
        left = left if isinstance(left, (int, float)) else 0
        right = right if isinstance(right, (int, float)) else 0
        usable = float(page_width) - float(left) - float(right)
        return usable if usable > 0 else None
    except (TypeError, ValueError):
        return None


def _fetch_resource(
    document_id: str,
    *,
    timeout: float,
    executable: str | None,
    include_comments: bool = False,
) -> Any:
    arguments = ["docs", "read_doc", "--documentId", document_id]
    if include_comments:
        arguments.append("--commentsIncluded")
    try:
        return run_gwscli_json(
            arguments,
            operation="Docs read",
            timeout=timeout,
            executable=executable,
        )
    except GwscliError as error:
        if _is_auth_message(str(error)):
            raise GwscliError(_auth_guidance("Docs read")) from error
        raise


def _run_update(
    session: DocumentSession,
    requests: list[dict[str, Any]],
    *,
    operation: str,
    revision_id: str | None,
) -> Any:
    if not requests:
        return None
    try:
        if session.timeout <= 0:
            raise GwscliError("timeout must be greater than zero.")
        cli = session.executable or shutil.which("gwscli")
        if not cli:
            raise GwscliError(
                "gwscli was not found on PATH; install it before writing."
            )
        arguments = [cli, "docs", "update_doc", "--documentId", session.document_id]
        for request in requests:
            arguments.extend(["--requests", json.dumps(request, ensure_ascii=False)])
        if revision_id:
            arguments.extend(
                ["--writeControl", json.dumps({"requiredRevisionId": revision_id})]
            )
        try:
            result = subprocess.run(
                arguments,
                input=ALLOW_ONCE_INPUT,
                capture_output=True,
                text=True,
                timeout=session.timeout,
                check=False,
                shell=False,
            )
        except subprocess.TimeoutExpired as error:
            raise GwscliError(
                f"gwscli {operation} timed out after {session.timeout:g} seconds."
            ) from error
        except OSError as error:
            raise GwscliError(f"Unable to run gwscli: {error}") from error
        if result.returncode:
            detail = result.stderr.strip()
            message = f"gwscli {operation} failed with exit code {result.returncode}"
            if detail:
                message += f": {detail}"
            if _is_auth_message(message):
                message += ". " + _auth_guidance(operation)
            raise GwscliError(message)
        try:
            payload = json.loads(result.stdout)
        except json.JSONDecodeError as error:
            raise GwscliError(
                f"gwscli returned invalid JSON for the {operation}."
            ) from error
        if isinstance(payload, Mapping) and payload.get("isError"):
            raise GwscliError(f"gwscli {operation} reported an error: {payload!r}.")
        return payload
    except GwscliError as error:
        if _is_auth_message(str(error)) and "manually" not in str(error):
            raise GwscliError(f"{error} {_auth_guidance(operation)}") from error
        raise


def _load_build_function(script_path: str) -> Any:
    from pathlib import Path as _Path

    path = _Path(script_path)
    if not path.is_file():
        raise GwscliError(f"Script file was not found: {script_path}.")
    module_name = "__gwscli_writer_script__"
    spec = importlib.util.spec_from_file_location(module_name, str(path))
    if spec is None or spec.loader is None:
        raise GwscliError(f"Unable to load script file: {script_path}.")
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception as error:
        raise GwscliError(f"Script file raised an error: {error}") from error
    build = getattr(module, "build", None)
    if not callable(build):
        raise GwscliError("Script file must expose a callable build(document).")
    return build


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="document_writer")
    parser.add_argument("--document-id", required=True)
    parser.add_argument("--script", required=True)
    parser.add_argument("--start-marker", default=None)
    parser.add_argument("--tab-id", default=None)
    parser.add_argument("--timeout", type=float, default=30)
    args = parser.parse_args(argv)

    try:
        document = DocumentSession.open(
            args.document_id,
            start_marker=args.start_marker,
            tab_id=args.tab_id,
            timeout=args.timeout,
        )
        build = _load_build_function(args.script)
        build(document)
        document.save()
        checks = document.verify()
    except GwscliError as error:
        print(str(error), file=sys.stderr)
        if _is_auth_message(str(error)):
            print(_auth_guidance("Docs update"), file=sys.stderr)
        return 1
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        print(
            "Verification failed for: " + ", ".join(sorted(failed)),
            file=sys.stderr,
        )
        return 1
    print(f"Document {args.document_id} updated and verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "DocumentSession",
    "main",
]
