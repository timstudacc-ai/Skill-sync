"""Phase-A / Phase-B request compilation (DocumentRenderer service)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from ..reading_docs import GwscliError
from ..writer_common import (
    _block_paragraph_specs,
    _clamp_to_segment,
    _paragraph_text,
    _segment_end,
    _tab_kwargs,
)
from .image_renderer import ImageRenderer
from .writer_lists import ListWriter
from .writer_paragraphs import ParagraphWriter
from .writer_tables import TableWriter

if TYPE_CHECKING:
    from ..writing_docs import DocumentSession


def _paragraph_has_page_break(element: Any) -> bool:
    """Return True when a body element is a paragraph containing a page break."""
    if not isinstance(element, Mapping) or "paragraph" not in element:
        return False
    paragraph = element.get("paragraph")
    if not isinstance(paragraph, Mapping):
        return False
    for item in paragraph.get("elements", []) or []:
        if isinstance(item, Mapping) and "pageBreak" in item:
            return True
    return False


def _paragraph_has_inline_object(element: Any) -> bool:
    """Return True when a body element is a paragraph carrying an inline image."""
    if not isinstance(element, Mapping) or "paragraph" not in element:
        return False
    paragraph = element.get("paragraph")
    if not isinstance(paragraph, Mapping):
        return False
    for item in paragraph.get("elements", []) or []:
        if isinstance(item, Mapping) and "inlineObjectElement" in item:
            return True
    return False


class DocumentRenderer:
    """Owns structure and formatting compilation for one session."""

    def __init__(self, session: DocumentSession) -> None:
        self._session = session
        self.paragraphs = ParagraphWriter()
        self.lists = ListWriter()
        self.tables = TableWriter()
        self.images = ImageRenderer()

    def compile_delete(
        self,
        elements: list[Any],
        marker_pos: int,
        marker_index: int,
    ) -> list[dict[str, Any]]:
        """Return the single delete request for the regenerated region.

        Refuses to delete anything before the regeneration marker. A trailing
        section break is left in place because deleting it can merge away the
        preserved front matter; the preceding paragraph newline is also kept.
        """
        if marker_index < 1:
            raise GwscliError(
                "Refusing to delete content before the regeneration marker."
            )
        deletable = elements[marker_pos:]
        if not deletable:
            return []
        first = deletable[0]
        first_start = first.get("startIndex") if isinstance(first, Mapping) else None
        if isinstance(first_start, int) and marker_index != first_start:
            raise GwscliError(
                "Refusing to delete content before the regeneration marker."
            )

        end = _segment_end(elements) - 1
        last = deletable[-1]
        if isinstance(last, Mapping) and "sectionBreak" in last:
            break_start = last.get("startIndex")
            if isinstance(break_start, int):
                end = min(end, break_start)
                if len(deletable) >= 2:
                    previous = deletable[-2]
                    previous_end = (
                        previous.get("endIndex")
                        if isinstance(previous, Mapping)
                        else None
                    )
                    if (
                        isinstance(previous, Mapping)
                        and "paragraph" in previous
                        and previous_end == break_start
                    ):
                        end = min(end, break_start - 1)
        end = _clamp_to_segment(elements, marker_index, end)
        if end <= marker_index:
            return []
        return [
            {
                "deleteContentRange": {
                    "range": {
                        "startIndex": marker_index,
                        "endIndex": end,
                        **_tab_kwargs(self._session.tab_id),
                    }
                }
            }
        ]

    def compile_insert(self, insertion_index: int) -> list[dict[str, Any]]:
        """Insert the skeleton at one index, highest-priority group first.

        Consecutive text blocks are coalesced into one ``insertText`` request;
        tables and page breaks remain dedicated structural requests because
        they are not text. Insert requests are emitted in reverse group order
        so that inserting everything at one index preserves document order.
        """
        location = {"index": insertion_index, **_tab_kwargs(self._session.tab_id)}
        groups = self._skeleton_groups()
        requests: list[dict[str, Any]] = []
        for kind, payload in reversed(groups):
            if kind == "text":
                requests.append(
                    {"insertText": {"location": dict(location), "text": payload}}
                )
            elif kind == "page_break":
                requests.append({"insertPageBreak": {"location": dict(location)}})
            elif kind == "image":
                requests.extend(self.images.structure_insert(payload, location))
                requests.append(
                    {
                        "insertText": {
                            "location": {
                                "index": insertion_index + 1,
                                **_tab_kwargs(self._session.tab_id),
                            },
                            "text": "\n",
                        }
                    }
                )
            else:
                requests.extend(self.tables.structure_insert(payload, location))
        return requests

    def compile_structure(
        self,
        elements: list[Any],
        marker_pos: int,
        marker_index: int,
    ) -> list[dict[str, Any]]:
        """Dry-run form: delete range plus skeleton inserts in one batch."""
        return [
            *self.compile_delete(elements, marker_pos, marker_index),
            *self.compile_insert(marker_index),
        ]

    def _bullet_reset_requests(self, elements: list[Any]) -> list[dict[str, Any]]:
        """Return the paragraph-bullet reset for the regenerated body range.

        The surviving terminal paragraph keeps the old last content
        paragraph's bullet properties, and inserted paragraphs inherit them.
        Clearing the range before named styles and real list bullets are
        applied prevents every regenerated line from becoming a list item.
        """
        start = self._session.regen_start_index
        if not isinstance(start, int):
            return []
        end = _segment_end(elements) - 1
        if end <= start:
            return []
        return [
            {
                "deleteParagraphBullets": {
                    "range": {
                        "startIndex": start,
                        "endIndex": end,
                        **_tab_kwargs(self._session.tab_id),
                    }
                }
            }
        ]

    def compile_formatting(
        self,
        elements: list[Any],
        marker_pos: int | None,
        *,
        fill_tables: bool = True,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Locate generated elements by content and compile style requests.

        Returns (style_requests, table_fill_requests). Style requests start
        with a bullet reset over the regenerated range so inherited list
        properties are cleared before named styles and real list bullets are
        applied. Table fill requests are sorted highest index first so cell
        text insertion does not shift later targets in the same batch.
        Elements are matched in document order with a monotonic cursor because
        Docs only sets indices; text-identical paragraphs elsewhere in the body
        must not match.
        """
        style_requests: list[dict[str, Any]] = self._bullet_reset_requests(elements)
        table_fill: list[dict[str, Any]] = []
        table_styles: list[dict[str, Any]] = []

        search_pos = marker_pos if isinstance(marker_pos, int) else 0
        search_pos = max(
            search_pos,
            min(self._session.front_element_count, max(0, len(elements) - 1)),
        )
        after_index: int | None = None

        def find_paragraph(text: str) -> Mapping[str, Any]:
            element = None
            for candidate in elements[search_pos:]:
                if not isinstance(candidate, Mapping) or "paragraph" not in candidate:
                    continue
                start = candidate.get("startIndex")
                if (
                    after_index is not None
                    and isinstance(start, int)
                    and start < after_index
                ):
                    continue
                if _paragraph_text(candidate.get("paragraph")).rstrip("\n") == text:
                    element = candidate
                    break
            if element is None:
                raise GwscliError(
                    f"Read-back structure is missing the paragraph {text!r}."
                )
            return element

        for block in self._session.blocks:
            kind = block.get("type")
            if kind in (
                "heading",
                "paragraph",
                "table_caption",
                "figure_caption",
                "hyperlink_paragraph",
            ):
                spec = _block_paragraph_specs(block)[0]
                element = find_paragraph(spec["text"])
                start = element.get("startIndex")
                end = element.get("endIndex")
                if not isinstance(start, int) or not isinstance(end, int):
                    raise GwscliError("Read-back paragraph is missing indices.")
                style_requests.extend(
                    self.paragraphs.compile_style(
                        block, start, end, _tab_kwargs(self._session.tab_id)
                    )
                )
                after_index = end
            elif kind in ("bullet_list", "numbered_list", "hyperlink_list"):
                ranges: list[tuple[int, int]] = []
                for spec in _block_paragraph_specs(block):
                    element = find_paragraph(spec["text"])
                    start = element.get("startIndex")
                    end = element.get("endIndex")
                    if not isinstance(start, int) or not isinstance(end, int):
                        raise GwscliError(
                            "Read-back list paragraph is missing indices."
                        )
                    ranges.append((start, end))
                    after_index = end
                style_requests.extend(
                    self.lists.compile_styles(
                        block, ranges, _tab_kwargs(self._session.tab_id)
                    )
                )
            elif kind == "page_break":
                element = None
                for candidate in elements[search_pos:]:
                    if not _paragraph_has_page_break(candidate):
                        continue
                    start = candidate.get("startIndex")
                    if (
                        after_index is not None
                        and isinstance(start, int)
                        and start < after_index
                    ):
                        continue
                    element = candidate
                    break
                if element is None:
                    raise GwscliError("Read-back structure is missing a page break.")
                end = element.get("endIndex")
                if isinstance(end, int):
                    after_index = end
            elif kind == "image":
                element = None
                for candidate in elements[search_pos:]:
                    if not _paragraph_has_inline_object(candidate):
                        continue
                    start = candidate.get("startIndex")
                    if (
                        after_index is not None
                        and isinstance(start, int)
                        and start < after_index
                    ):
                        continue
                    element = candidate
                    break
                if element is None:
                    raise GwscliError(
                        "Read-back structure is missing an inserted image."
                    )
                start = element.get("startIndex")
                end = element.get("endIndex")
                if not isinstance(start, int) or not isinstance(end, int):
                    raise GwscliError("Read-back image paragraph is missing indices.")
                style_requests.extend(
                    self.images.compile_alignment(
                        block, start, end, self._session.tab_id
                    )
                )
                after_index = end
            elif kind == "table":
                element = None
                for candidate in elements[search_pos:]:
                    if not isinstance(candidate, Mapping) or "table" not in candidate:
                        continue
                    start = candidate.get("startIndex")
                    if (
                        after_index is not None
                        and isinstance(start, int)
                        and start < after_index
                    ):
                        continue
                    element = candidate
                    break
                if element is None:
                    raise GwscliError(
                        "Read-back structure is missing an inserted table."
                    )
                self.tables.compile_fill(
                    element,
                    block,
                    table_fill,
                    table_styles,
                    tab_id=self._session.tab_id,
                    usable_width_pt=self._session.usable_width_pt,
                )
                end = element.get("endIndex")
                if isinstance(end, int):
                    after_index = end
            else:
                raise GwscliError(f"Unknown block type: {kind!r}.")

        if not fill_tables:
            table_fill = []
        else:
            table_fill.sort(
                key=lambda request: request["insertText"]["location"]["index"],
                reverse=True,
            )
        return style_requests + table_styles, table_fill

    def _skeleton_groups(self) -> list[tuple[str, Any]]:
        """Group consecutive text blocks so one insert covers a run of text.

        Tables, images, and page breaks are structural and stay in their own
        groups; ``compile_insert`` emits groups in reverse order.
        """
        groups: list[tuple[str, Any]] = []
        text_parts: list[str] = []

        def flush_text() -> None:
            if text_parts:
                groups.append(("text", "".join(text_parts)))
                text_parts.clear()

        for block in self._session.blocks:
            kind = block.get("type")
            if kind in (
                "heading",
                "paragraph",
                "table_caption",
                "figure_caption",
                "hyperlink_paragraph",
            ):
                text_parts.append(_block_paragraph_specs(block)[0]["text"] + "\n")
            elif kind in ("bullet_list", "numbered_list", "hyperlink_list"):
                for spec in _block_paragraph_specs(block):
                    text_parts.append(spec["text"] + "\n")
            elif kind == "page_break":
                flush_text()
                groups.append(("page_break", None))
            elif kind == "image":
                flush_text()
                groups.append(("image", block))
            elif kind == "table":
                flush_text()
                groups.append(("table", block))
            else:
                raise GwscliError(f"Unknown block type: {kind!r}.")
        flush_text()
        return groups


__all__ = [
    "DocumentRenderer",
]
