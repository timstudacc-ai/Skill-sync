"""Track body-anchored reviewer comments across document regeneration."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from ..reading_docs.annotations import collect_comment_anchors, parse_comment_threads
from ..writer_common import _paragraph_text, _resolve_tab_resource, _segment_end


class OrphanedCommentTracker:
    """Track comments before regeneration and detect those left unanchored."""

    def __init__(self) -> None:
        self.tracked_comments: list[dict[str, Any]] = []
        self.orphaned_comments: list[dict[str, Any]] = []

    def reset(self) -> None:
        """Clear state before a new save pass."""
        self.tracked_comments = []
        self.orphaned_comments = []

    def track_before_regeneration(
        self,
        resource: Mapping[str, Any],
        tab_id: str | None,
        marker_index: int,
        elements: Sequence[Any],
    ) -> list[dict[str, Any]]:
        """Record comments whose body anchors overlap the region about to be deleted.

        Only comments in the target tab with at least one non-segment range
        crossing ``marker_index`` are tracked; front-matter comments keep their
        anchors and never need follow-up.
        """
        _resolved_id, document_tab = _resolve_tab_resource(resource, tab_id)
        anchors = collect_comment_anchors(
            [(tab_id, document_tab.get("commentAnchors"))]
        )
        if not anchors:
            self.tracked_comments = []
            self.orphaned_comments = []
            return self.tracked_comments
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
        self.tracked_comments = tracked
        self.orphaned_comments = []
        return self.tracked_comments

    def detect_orphaned(
        self,
        resource: Mapping[str, Any],
        tab_id: str | None,
    ) -> list[dict[str, Any]]:
        """Report tracked comments that no longer overlap any rendered body span.

        A missing anchor or an anchor that lost all body overlap counts as
        orphaned; the Docs API provides no way to re-anchor it automatically.
        """
        if not self.tracked_comments:
            self.orphaned_comments = []
            return self.orphaned_comments
        _resolved_id, document_tab = _resolve_tab_resource(resource, tab_id)
        anchors = collect_comment_anchors(
            [(tab_id, document_tab.get("commentAnchors"))]
        )
        spans = _rendered_body_spans(document_tab)
        orphaned: list[dict[str, Any]] = []
        for comment in self.tracked_comments:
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
        self.orphaned_comments = orphaned
        return self.orphaned_comments

    def warning_message(self) -> str | None:
        """Return the user-facing orphan warning, or ``None`` when nothing was orphaned."""
        if not self.orphaned_comments:
            return None
        count = len(self.orphaned_comments)
        return (
            f"{count} body-anchored comment(s) were orphaned by body "
            "regeneration and moved outside the rendered text; re-anchor "
            "them manually in Google Docs."
        )


def _range_overlaps_region(
    doc_range: Any, marker_index: int, segment_end: int
) -> bool:
    """Return True when a non-segment range overlaps [marker_index, segment_end)."""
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
    """Return True when a non-segment range overlaps any rendered body span."""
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
    """Collect body spans for elements the reader actually renders."""
    body = document_tab.get("body")
    elements = body.get("content") if isinstance(body, Mapping) else None
    if not isinstance(elements, list):
        return []
    return _rendered_spans(elements)


def _rendered_spans(elements: Sequence[Any]) -> list[tuple[int, int]]:
    """Return spans of non-empty paragraphs, tables, and ToC children.

    Empty paragraphs produce no Markdown block, so an anchor on one counts as
    orphaned; this matches the reader's placement rules.
    """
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


__all__ = [
    "OrphanedCommentTracker",
]
