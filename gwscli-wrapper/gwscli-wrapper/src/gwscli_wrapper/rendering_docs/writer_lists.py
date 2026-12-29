"""Bulleted/numbered list feature module (ListWriter service)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from ..reading_docs import GwscliError
from ..writer_common import (
    BULLET_PRESET,
    NUMBERED_PRESET,
    _block_paragraph_specs,
)
from .hyperlink_writer import HyperlinkWriter
from .style_renderer import merge_paragraph_style, merge_text_style


class ListWriter:
    """Stateless service compiling list structure and bullet-style requests."""

    def __init__(self) -> None:
        self._hyperlinks = HyperlinkWriter()

    def normalize_items(
        self, items: Sequence[Any], *, ordered: bool
    ) -> list[dict[str, str]]:
        """Validate list items into ``{"text", "suffix"}`` records.

        ``suffix`` exists so a caller can append punctuation to an item's text
        without it becoming part of the linked/plain run structure.
        """
        if not isinstance(items, (list, tuple)) or not items:
            raise GwscliError("list items must be a non-empty list.")
        normalized: list[dict[str, str]] = []
        for item in items:
            if isinstance(item, str):
                if not item:
                    raise GwscliError("list item text must be non-empty.")
                normalized.append({"text": item, "suffix": ""})
            elif isinstance(item, (list, tuple)) and len(item) == 2:
                text, suffix = item
                if not isinstance(text, str) or not text:
                    raise GwscliError("list item text must be a non-empty string.")
                if not isinstance(suffix, str):
                    raise GwscliError("list item suffix must be a string.")
                normalized.append({"text": text, "suffix": suffix})
            else:
                raise GwscliError(
                    "list items must be strings or (text, suffix) tuples."
                )
        return normalized

    def structure_insert(
        self,
        block: Mapping[str, Any],
        location: Mapping[str, Any],
    ) -> list[dict[str, Any]]:
        """Build inserts for a plain list; each item goes in at the same index."""
        inserts: list[dict[str, Any]] = []
        kind = block.get("type")
        if kind in ("bullet_list", "numbered_list"):
            # Reversed insertion preserves the original item order.
            for spec in reversed(_block_paragraph_specs(block)):
                inserts.append(
                    {"insertText": {"location": dict(location), "text": spec["text"] + "\n"}}
                )
        return inserts

    def compile_styles(
        self,
        block: Mapping[str, Any],
        ranges: Sequence[tuple[int, int]],
        tab_kwargs: Mapping[str, Any],
    ) -> list[dict[str, Any]]:
        """Apply bullet/number preset, paragraph overrides, and text overrides per item."""
        kind = block.get("type")
        style = block.get("style")
        if style is not None and style.preset is not None:
            preset = style.preset
        elif kind == "hyperlink_list":
            preset = NUMBERED_PRESET if block.get("ordered") else BULLET_PRESET
        else:
            preset = BULLET_PRESET if kind == "bullet_list" else NUMBERED_PRESET
        requests: list[dict[str, Any]] = []
        for start, end in ranges:
            text_end = max(start, end - 1)
            requests.append(
                {
                    "updateParagraphStyle": {
                        "range": {
                            "startIndex": start,
                            "endIndex": text_end,
                            **tab_kwargs,
                        },
                        "paragraphStyle": {"namedStyleType": "NORMAL_TEXT"},
                        "fields": "namedStyleType",
                    }
                }
            )
            requests.append(
                {
                    "createParagraphBullets": {
                        "range": {
                            "startIndex": start,
                            "endIndex": text_end,
                            **tab_kwargs,
                        },
                        "bulletPreset": preset,
                    }
                }
            )
        if style is not None and style.paragraph_style is not None:
            paragraph_style, fields = merge_paragraph_style(
                {}, [], style.paragraph_style
            )
            if fields:
                for start, end in ranges:
                    requests.append(
                        {
                            "updateParagraphStyle": {
                                "range": {
                                    "startIndex": start,
                                    "endIndex": max(start, end - 1),
                                    **tab_kwargs,
                                },
                                "paragraphStyle": paragraph_style,
                                "fields": ",".join(fields),
                            }
                        }
                    )
        if style is not None and style.text_style is not None:
            text_style, fields = merge_text_style(
                {}, [], style.text_style
            )
            if fields:
                for start, end in ranges:
                    requests.append(
                        {
                            "updateTextStyle": {
                                "range": {
                                    "startIndex": start,
                                    "endIndex": max(start, end - 1),
                                    **tab_kwargs,
                                },
                                "textStyle": text_style,
                                "fields": ",".join(fields),
                            }
                        }
                    )
        if kind == "hyperlink_list":
            requests.extend(self.insert_hyperlink(block, ranges, tab_kwargs))
        return requests

    def insert_hyperlink(
        self,
        block: Mapping[str, Any],
        ranges: Sequence[tuple[int, int]],
        tab_kwargs: Mapping[str, Any],
    ) -> list[dict[str, Any]]:
        """Return link requests for list items that carry hyperlink runs."""
        if block.get("type") != "hyperlink_list":
            return []
        requests: list[dict[str, Any]] = []
        for item, (start, end) in zip(block.get("items", []), ranges):
            requests.extend(
                self._hyperlinks.compile_runs(
                    item.get("runs", []), start, max(start, end - 1), tab_kwargs
                )
            )
        return requests


__all__ = [
    "ListWriter",
]
