"""Headings and paragraph feature module (ParagraphWriter service)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..writer_common import (
    _block_paragraph_specs,
    _tab_kwargs,
    _utf16_len,
)
from .hyperlink_writer import HyperlinkWriter


class ParagraphWriter:
    """Stateless service compiling paragraph-area structure and style requests."""

    def __init__(self) -> None:
        self._hyperlinks = HyperlinkWriter()

    def structure_insert(
        self,
        block: Mapping[str, Any],
        location: Mapping[str, Any],
    ) -> list[dict[str, Any]]:
        """Structure insert(s) for one headings/paragraphs-area block."""
        kind = block.get("type")
        if kind in ("heading", "paragraph", "table_caption", "figure_caption"):
            text = _block_paragraph_specs(block)[0]["text"] + "\n"
            return [{"insertText": {"location": dict(location), "text": text}}]
        if kind == "page_break":
            return [{"insertPageBreak": {"location": dict(location)}}]
        return []

    def compile_style(
        self,
        block: Mapping[str, Any],
        start: int,
        end: int,
        tab_kwargs: Mapping[str, Any],
    ) -> list[dict[str, Any]]:
        """Return style requests for one heading/paragraph/caption element."""
        text_end = max(start, end - 1)
        requests: list[dict[str, Any]] = []
        spec = _block_paragraph_specs(block)[0]
        fields: list[str] = []
        paragraph_style: dict[str, Any] = {}
        if spec.get("style"):
            paragraph_style["namedStyleType"] = spec["style"]
            fields.append("namedStyleType")
        if spec.get("alignment"):
            paragraph_style["alignment"] = spec["alignment"]
            fields.append("alignment")
        kind = block.get("type")
        if kind in ("table_caption", "figure_caption"):
            paragraph_style["indentStart"] = {"magnitude": 0, "unit": "PT"}
            paragraph_style["indentFirstLine"] = {"magnitude": 0, "unit": "PT"}
            fields.extend(["indentStart", "indentFirstLine"])
        if fields:
            requests.append(
                {
                    "updateParagraphStyle": {
                        "range": {
                            "startIndex": start,
                            "endIndex": text_end,
                            **tab_kwargs,
                        },
                        "paragraphStyle": paragraph_style,
                        "fields": ",".join(fields),
                    }
                }
            )
        if kind in ("table_caption", "figure_caption"):
            full = spec["text"]
            label = str(block.get("label", ""))
            label_end = start + _utf16_len(label)
            requests.append(
                {
                    "updateTextStyle": {
                        "range": {
                            "startIndex": start,
                            "endIndex": min(label_end, text_end),
                            **tab_kwargs,
                        },
                        "textStyle": {"bold": True, "italic": True},
                        "fields": "bold,italic",
                    }
                }
            )
            if _utf16_len(full) > _utf16_len(label):
                requests.append(
                    {
                        "updateTextStyle": {
                            "range": {
                                "startIndex": min(label_end, text_end),
                                "endIndex": text_end,
                                **tab_kwargs,
                            },
                            "textStyle": {"italic": True},
                            "fields": "italic",
                        }
                    }
                )
        if kind == "paragraph" and (block.get("bold") or block.get("italic")):
            text_style: dict[str, Any] = {}
            fields_t: list[str] = []
            if block.get("bold"):
                text_style["bold"] = True
                fields_t.append("bold")
            if block.get("italic"):
                text_style["italic"] = True
                fields_t.append("italic")
            requests.append(
                {
                    "updateTextStyle": {
                        "range": {
                            "startIndex": start,
                            "endIndex": text_end,
                            **tab_kwargs,
                        },
                        "textStyle": text_style,
                        "fields": ",".join(fields_t),
                    }
                }
            )
        if kind == "hyperlink_paragraph":
            requests.extend(self.insert_hyperlink(block, start, end, tab_kwargs))
        return requests

    def insert_hyperlink(
        self,
        block: Mapping[str, Any],
        start: int,
        end: int,
        tab_kwargs: Mapping[str, Any],
    ) -> list[dict[str, Any]]:
        """Return link requests for a paragraph that carries hyperlink runs."""
        if block.get("type") != "hyperlink_paragraph":
            return []
        text_end = max(start, end - 1)
        return self._hyperlinks.compile_runs(
            block.get("runs", []), start, text_end, tab_kwargs
        )


def tab_kwargs_for(tab_id: str | None) -> dict[str, str]:
    return _tab_kwargs(tab_id)


__all__ = [
    "ParagraphWriter",
]
