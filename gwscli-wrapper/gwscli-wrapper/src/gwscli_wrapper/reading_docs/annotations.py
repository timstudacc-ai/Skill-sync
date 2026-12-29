"""Parse Google Docs comments and suggestions and render them as Markdown."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from .common import GwscliError

_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}")
_ACTION_TEXTS = {
    "RESOLVE": "resolved the thread",
    "REOPEN": "reopened the thread",
    "ACCEPT": "accepted the suggestion",
    "REJECT": "rejected the suggestion",
}
_MAX_QUOTE_LENGTH = 120


@dataclass(frozen=True)
class DocRange:
    """One Docs API range in UTF-16 code units.

    A non-empty ``segment_id`` marks a header, footer, or footnote rather than
    body content; such ranges are never placed inline.
    """

    start_index: int | None
    end_index: int | None
    tab_id: str | None
    segment_id: str


@dataclass(frozen=True)
class Post:
    """One comment reply or suggestion discussion post."""

    author: str
    content: str
    created: str
    deleted: bool
    action: str


@dataclass(frozen=True)
class CommentThread:
    """Normalized comment thread with its anchor ID and rendered fields."""

    comment_id: str
    anchor_id: str | None
    author: str
    content: str
    status: str
    created: str
    quote: str
    replies: tuple[Post, ...]
    action: str = ""


@dataclass(frozen=True)
class SuggestionThread:
    """Normalized suggestion thread; the change description lives in ``summary``."""

    suggestion_id: str
    author: str
    summary: str
    status: str
    created: str
    quote: str
    replies: tuple[Post, ...]
    action: str = ""


@dataclass(frozen=True)
class Placement:
    """A thread paired with the ranges it should be attached to."""

    thread: CommentThread | SuggestionThread
    tab_id: str | None
    ranges: tuple[DocRange, ...]


@dataclass(frozen=True)
class PlacedAnnotation:
    """A thread assigned to one rendered block or to the appendix."""

    thread: CommentThread | SuggestionThread
    tab_id: str | None
    tab_index: int | None
    include_quote: bool
    start_index: int | None


def parse_comment_threads(
    document: Mapping[str, Any], enabled: bool
) -> list[CommentThread]:
    """Validate and normalize ``content.comments`` when comments are enabled.

    A missing or ``None`` array is treated as empty; any other non-list value
    is a hard error so a malformed response is never mistaken for "no comments".
    Disabled calls return an empty list without touching the payload.
    """
    if not enabled:
        return []
    raw_comments = document.get("comments")
    if raw_comments is None:
        raw_comments = []
    elif not isinstance(raw_comments, list):
        raise GwscliError("Unexpected Docs response: comments must be an array.")

    threads: list[CommentThread] = []
    for item in raw_comments:
        if not isinstance(item, Mapping):
            raise GwscliError(
                "Unexpected Docs response: comment thread must be an object."
            )
        head_post = item.get("headPost")
        if not isinstance(head_post, Mapping):
            raise GwscliError(
                "Unexpected Docs response: comment thread is missing headPost."
            )
        anchor_id = item.get("anchorId")
        threads.append(
            CommentThread(
                comment_id=_string(item.get("commentId")),
                anchor_id=anchor_id
                if isinstance(anchor_id, str) and anchor_id
                else None,
                author=_author_name(head_post.get("author")),
                content=_string(head_post.get("content")),
                status=_string(item.get("status")),
                created=_format_date(head_post.get("createTime")),
                quote=_string(item.get("plainTextQuote")),
                replies=_parse_replies(item.get("replies")),
                action=_string(head_post.get("commentAction")),
            )
        )
    return threads


def parse_suggestion_threads(
    document: Mapping[str, Any], enabled: bool
) -> list[SuggestionThread]:
    """Validate and normalize ``content.suggestions`` when suggestions are enabled."""
    if not enabled:
        return []
    raw_suggestions = document.get("suggestions")
    if raw_suggestions is None:
        raw_suggestions = []
    elif not isinstance(raw_suggestions, list):
        raise GwscliError("Unexpected Docs response: suggestions must be an array.")

    threads: list[SuggestionThread] = []
    for item in raw_suggestions:
        if not isinstance(item, Mapping):
            raise GwscliError(
                "Unexpected Docs response: suggestion thread must be an object."
            )
        head_post = item.get("headPost")
        if not isinstance(head_post, Mapping):
            raise GwscliError(
                "Unexpected Docs response: suggestion thread is missing headPost."
            )
        threads.append(
            SuggestionThread(
                suggestion_id=_string(item.get("suggestionId")),
                author=_author_name(head_post.get("author")),
                summary=_string(item.get("summaryText")),
                status=_string(item.get("status")),
                created=_format_date(head_post.get("createTime")),
                quote="",
                replies=_parse_replies(item.get("replies")),
                action=_string(head_post.get("suggestionAction")),
            )
        )
    return threads


def collect_comment_anchors(
    tab_anchors: Sequence[tuple[str | None, Any]],
) -> dict[str, list[DocRange]]:
    """Flatten per-tab ``commentAnchors`` maps into ``anchorId -> ranges``.

    Each input item is ``(owning_tab_id, anchor_map)``. A range without its own
    ``tabId`` inherits the tab that owns the map, because gwscli attaches the
    map only to the anchored tab.
    """
    anchors: dict[str, list[DocRange]] = {}
    for owning_tab_id, anchor_map in tab_anchors:
        if not isinstance(anchor_map, Mapping):
            continue
        for anchor_key, anchor in anchor_map.items():
            if not isinstance(anchor, Mapping):
                continue
            anchor_id = anchor.get("anchorId")
            if not isinstance(anchor_id, str) or not anchor_id:
                if isinstance(anchor_key, str) and anchor_key:
                    anchor_id = anchor_key
                else:
                    continue
            ranges = anchor.get("ranges")
            if not isinstance(ranges, list):
                continue
            for raw_range in ranges:
                if not isinstance(raw_range, Mapping):
                    continue
                doc_range = DocRange(
                    start_index=_int(raw_range.get("startIndex")),
                    end_index=_int(raw_range.get("endIndex")),
                    tab_id=_tab_id(raw_range.get("tabId"), owning_tab_id),
                    segment_id=_string(raw_range.get("segmentId")),
                )
                anchors.setdefault(anchor_id, []).append(doc_range)
    return anchors


def collect_suggestion_ranges(
    tabs: Sequence[tuple[str | None, Any]],
    suggestion_ids: set[str],
) -> dict[str, list[DocRange]]:
    """Locate suggestion IDs in tab bodies and record their enclosing spans.

    Suggestion markers appear under many type-specific keys, so the walk is
    schema-agnostic: any scalar string equal to a known suggestion ID records
    the span carried by its nearest enclosing element. Document-level
    ``suggested*`` maps have no body span and therefore land in the appendix.
    """
    if not suggestion_ids:
        return {}

    found: dict[str, list[DocRange]] = {}
    for tab_id, document_tab in tabs:
        if not isinstance(document_tab, Mapping):
            continue
        body = document_tab.get("body")
        elements = body.get("content") if isinstance(body, Mapping) else None
        if isinstance(elements, list):
            _walk_suggestion_ids(elements, suggestion_ids, None, None, tab_id, found)
        for key, value in document_tab.items():
            if not isinstance(key, str) or not key.startswith("suggested"):
                continue
            _walk_suggestion_ids(value, suggestion_ids, None, None, tab_id, found)
    return found


def place_annotations(
    comment_threads: Sequence[CommentThread],
    suggestion_threads: Sequence[SuggestionThread],
    comment_anchors: Mapping[str, Sequence[DocRange]],
    suggestion_ranges: Mapping[str, Sequence[DocRange]],
    tab_blocks: Sequence[tuple[str | None, Sequence[Any]]],
) -> tuple[dict[tuple[int, int], list[PlacedAnnotation]], list[PlacedAnnotation]]:
    """Assign each thread to one trailing block or to the appendix.

    Returns ``({(tab_index, block_index): [PlacedAnnotation, ...]}, appendix)``.
    A thread is emitted once after the highest-index overlapping block, even
    when its anchor spans several paragraphs or ranges. Overlaps in more than
    one block, table targets, and non-body ranges request a quote line so the
    reader can see what the callout refers to. Ordering within a block is by
    anchor start, then comment before suggestion, then thread ID for
    deterministic output.
    """
    groups = list(tab_blocks)
    groups_by_tab: dict[str | None, list[int]] = {}
    for index, (tab_id, _) in enumerate(groups):
        groups_by_tab.setdefault(tab_id, []).append(index)

    def group_for(tab_id: str | None) -> int | None:
        indices = groups_by_tab.get(tab_id, [])
        return indices[0] if len(indices) == 1 else None

    def primary_group(raw_ranges: Sequence[DocRange]) -> int | None:
        for doc_range in raw_ranges:
            index = group_for(doc_range.tab_id)
            if index is not None:
                return index
        return None

    placements: list[Placement] = []
    for thread in comment_threads:
        ranges = (
            tuple(comment_anchors.get(thread.anchor_id, ())) if thread.anchor_id else ()
        )
        tab_id = ranges[0].tab_id if ranges else None
        placements.append(Placement(thread=thread, tab_id=tab_id, ranges=ranges))
    for thread in suggestion_threads:
        ranges = tuple(suggestion_ranges.get(thread.suggestion_id, ()))
        tab_id = ranges[0].tab_id if ranges else None
        placements.append(Placement(thread=thread, tab_id=tab_id, ranges=ranges))

    assignments: dict[tuple[int, int], list[PlacedAnnotation]] = {}
    appendix: list[PlacedAnnotation] = []

    for placement in placements:
        thread = placement.thread
        raw_ranges = placement.ranges
        has_segment_range = any(doc_range.segment_id for doc_range in raw_ranges)
        merged = _merge_ranges(raw_ranges)
        overlapping: dict[tuple[int, int], Any] = {}

        for doc_range in merged:
            group_index = group_for(doc_range.tab_id)
            if group_index is None:
                continue
            if doc_range.start_index is None or doc_range.end_index is None:
                continue
            blocks = groups[group_index][1]
            for block_index, block in enumerate(blocks):
                block_start = _int(getattr(block, "start", None))
                block_end = _int(getattr(block, "end", None))
                if block_start is None or block_end is None:
                    continue
                if (
                    block_start < doc_range.end_index
                    and doc_range.start_index < block_end
                ):
                    overlapping[(group_index, block_index)] = block

        if not overlapping:
            tab_index = primary_group(raw_ranges)
            appendix.append(
                PlacedAnnotation(
                    thread=thread,
                    tab_id=(
                        groups[tab_index][0]
                        if tab_index is not None
                        else placement.tab_id
                    ),
                    tab_index=tab_index,
                    include_quote=True,
                    start_index=None,
                )
            )
            continue

        target_key = max(overlapping, key=lambda key: (key[0], key[1]))
        target_block = overlapping[target_key]
        include_quote = (
            len(overlapping) > 1
            or has_segment_range
            or bool(getattr(target_block, "is_table", False))
        )
        start_index = min(
            doc_range.start_index
            for doc_range in merged
            if doc_range.start_index is not None
        )
        assignments.setdefault(target_key, []).append(
            PlacedAnnotation(
                thread=thread,
                tab_id=groups[target_key[0]][0],
                tab_index=target_key[0],
                include_quote=include_quote,
                start_index=start_index,
            )
        )

    for placed_list in assignments.values():
        placed_list.sort(key=_placement_sort_key)

    return assignments, appendix


def render_callout(
    thread: CommentThread | SuggestionThread,
    *,
    include_quote: bool = False,
    tab_title: str | None = None,
) -> str:
    """Render one thread as a Markdown blockquote callout.

    Every line is prefixed with ``>`` so arbitrary multi-line user content
    cannot escape the blockquote and inject Markdown headings or rules.
    """
    label = "Comment" if isinstance(thread, CommentThread) else "Suggestion"
    header_parts = [label, thread.author]
    if thread.status.strip():
        header_parts.append(thread.status.strip())
    if thread.created:
        header_parts.append(thread.created)
    if tab_title and tab_title.strip():
        header_parts.append(f"Tab: {tab_title.strip()}")

    blocks = [f"**{' · '.join(header_parts)}**", _thread_body(thread)]
    if include_quote and thread.quote.strip():
        blocks.append(_quote_line(thread.quote))
    for reply in thread.replies:
        if reply.deleted:
            continue
        blocks.append(_reply_line(reply))

    lines = "\n\n".join(blocks).split("\n")
    return "\n".join(f"> {line}" if line else ">" for line in lines)


def _merge_ranges(ranges: Sequence[DocRange]) -> list[DocRange]:
    """Drop non-placeable ranges and merge overlapping ranges within a tab.

    Touching ranges are merged because one anchor covering adjacent paragraphs
    must emit a single callout.
    """
    placeable = [
        doc_range
        for doc_range in ranges
        if doc_range.start_index is not None
        and doc_range.end_index is not None
        and doc_range.end_index >= doc_range.start_index
        and not doc_range.segment_id
    ]
    ordered = sorted(
        placeable,
        key=lambda doc_range: (
            doc_range.tab_id is not None,
            doc_range.tab_id or "",
            doc_range.start_index if doc_range.start_index is not None else 0,
            doc_range.end_index if doc_range.end_index is not None else 0,
        ),
    )

    merged: list[DocRange] = []
    for doc_range in ordered:
        if (
            merged
            and merged[-1].tab_id == doc_range.tab_id
            and doc_range.start_index is not None
            and merged[-1].end_index is not None
            and doc_range.start_index <= merged[-1].end_index
        ):
            previous = merged[-1]
            merged[-1] = DocRange(
                start_index=previous.start_index,
                end_index=max(
                    previous.end_index,
                    doc_range.end_index
                    if doc_range.end_index is not None
                    else previous.end_index,
                ),
                tab_id=previous.tab_id,
                segment_id="",
            )
        else:
            merged.append(doc_range)
    return merged


def _placement_sort_key(placed: PlacedAnnotation) -> tuple[int, int, str]:
    """Sort callouts deterministically: anchor start, type, then thread ID."""
    return (
        placed.start_index if placed.start_index is not None else 0,
        0 if isinstance(placed.thread, CommentThread) else 1,
        _thread_id(placed.thread),
    )


def _thread_id(thread: CommentThread | SuggestionThread) -> str:
    if isinstance(thread, CommentThread):
        return thread.comment_id
    return thread.suggestion_id


def _thread_body(thread: CommentThread | SuggestionThread) -> str:
    """Return the callout body.

    Action-only comments fall back to the quote text before using the explicit
    ``*(no text)*`` marker, so threads created by resolve/reopen actions still
    identify what they referred to.
    """
    if isinstance(thread, CommentThread):
        content = thread.content.strip()
        if content:
            return content
        action = _action_text(thread.action)
        if action and thread.quote.strip():
            return thread.quote.strip()
        return "*(no text)*"
    summary = thread.summary.strip()
    return summary or "*(suggestion has no summary)*"


def _reply_line(post: Post) -> str:
    """Render one non-deleted reply, including action-only replies."""
    content = post.content.strip()
    if content:
        parts = ["Reply", post.author]
        if post.created:
            parts.append(post.created)
        return f"{' · '.join(parts)}: {content}"
    action = _action_text(post.action)
    if action:
        return f"*{action}*"
    parts = ["Reply", post.author]
    if post.created:
        parts.append(post.created)
    return f"{' · '.join(parts)}: *(no text)*"


def _quote_line(quote: str) -> str:
    """Render an anchored-text quote on one collapsed, truncated line."""
    collapsed = " ".join(quote.split())
    if len(collapsed) > _MAX_QUOTE_LENGTH:
        collapsed = collapsed[:_MAX_QUOTE_LENGTH] + "…"
    return f"*Anchored to: “{collapsed}”*"


def _walk_suggestion_ids(
    node: Any,
    suggestion_ids: set[str],
    start_index: int | None,
    end_index: int | None,
    tab_id: str | None,
    found: dict[str, list[DocRange]],
) -> None:
    """Record spans for suggestion IDs anywhere inside a nested JSON node.

    The current span is inherited down the tree so a marker found in a text
    run or paragraph map maps back to its enclosing structural element.
    """
    if isinstance(node, Mapping):
        span_start = _int(node.get("startIndex"))
        span_end = _int(node.get("endIndex"))
        if span_start is not None and span_end is not None:
            start_index, end_index = span_start, span_end
        for key, value in node.items():
            if isinstance(key, str) and key in suggestion_ids:
                _record_suggestion(found, key, start_index, end_index, tab_id)
            _walk_suggestion_ids(
                value, suggestion_ids, start_index, end_index, tab_id, found
            )
    elif isinstance(node, list):
        for item in node:
            _walk_suggestion_ids(
                item, suggestion_ids, start_index, end_index, tab_id, found
            )
    elif isinstance(node, str):
        if node in suggestion_ids:
            _record_suggestion(found, node, start_index, end_index, tab_id)


def _record_suggestion(
    found: dict[str, list[DocRange]],
    suggestion_id: str,
    start_index: int | None,
    end_index: int | None,
    tab_id: str | None,
) -> None:
    """Append one suggestion range, allowing ``None`` spans for appendix use."""
    found.setdefault(suggestion_id, []).append(
        DocRange(
            start_index=start_index,
            end_index=end_index,
            tab_id=tab_id,
            segment_id="",
        )
    )


def _parse_replies(raw_replies: Any) -> tuple[Post, ...]:
    """Treat an absent or non-list ``replies`` field as no replies."""
    if not isinstance(raw_replies, list):
        return ()
    return tuple(_parse_post(item) for item in raw_replies)


def _parse_post(raw: Any) -> Post:
    """Normalize one reply post; comment and suggestion actions share a shape."""
    if not isinstance(raw, Mapping):
        raise GwscliError(
            "Unexpected Docs response: annotation post must be an object."
        )
    action = raw.get("commentAction")
    if not isinstance(action, str) or not action:
        action = raw.get("suggestionAction")
    return Post(
        author=_author_name(raw.get("author")),
        content=_string(raw.get("content")),
        created=_format_date(raw.get("createTime")),
        deleted=raw.get("deleted") is True,
        action=_string(action),
    )


def _author_name(value: Any) -> str:
    """Return a display name, marking anonymous and missing authors explicitly."""
    if not isinstance(value, Mapping):
        return "(unknown author)"
    if value.get("anonymous") is True:
        return "(anonymous)"
    display_name = _string(value.get("displayName")).strip()
    return display_name or "(unknown author)"


def _action_text(value: Any) -> str | None:
    """Map action enum values (with or without a suffix prefix) to prose."""
    action = _string(value).strip().upper()
    if action in _ACTION_TEXTS:
        return _ACTION_TEXTS[action]
    for suffix, text in _ACTION_TEXTS.items():
        if action.endswith("_" + suffix):
            return text
    return None


def _format_date(value: Any) -> str:
    """Keep only the ``YYYY-MM-DD`` prefix of timestamps to avoid timezone noise."""
    text = _string(value).strip()
    if not text:
        return ""
    if _DATE_PATTERN.match(text):
        return text[:10]
    return text


def _tab_id(value: Any, fallback: str | None) -> str | None:
    """Use the range's own tab ID, falling back to the owning anchor-map tab."""
    if isinstance(value, str) and value:
        return value
    if isinstance(fallback, str) and fallback:
        return fallback
    return None


def _string(value: Any) -> str:
    """Coerce non-string JSON values to an empty string for rendering."""
    return value if isinstance(value, str) else ""


def _int(value: Any) -> int | None:
    """Accept only real integers; booleans are not valid Docs indices."""
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return None


__all__ = [
    "CommentThread",
    "DocRange",
    "PlacedAnnotation",
    "Placement",
    "Post",
    "SuggestionThread",
    "collect_comment_anchors",
    "collect_suggestion_ranges",
    "parse_comment_threads",
    "parse_suggestion_threads",
    "place_annotations",
    "render_callout",
]
