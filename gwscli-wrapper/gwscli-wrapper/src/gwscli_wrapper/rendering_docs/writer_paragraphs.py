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
from .style_renderer import merge_paragraph_style, merge_text_style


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
        """Return style requests for one heading/paragraph/caption element.

        Captions split the label and description runs so the label keeps the
        bold+italic default and only the description gets italics, unless a
        ``CaptionStyle`` overrides them. Hyperlink paragraphs add link requests
        after the text-style pass.
        """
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
        paragraph_override = None
        if kind in ("table_caption", "figure_caption"):
            caption_style = block.get("style")
            if caption_style is not None:
                paragraph_override = caption_style.paragraph_style
        else:
            paragraph_override = block.get("paragraph_style")
        paragraph_style, fields = merge_paragraph_style(
            paragraph_style, fields, paragraph_override
        )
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
            caption_style = block.get("style")
            label_text_style = (
                caption_style.label_text_style
                if caption_style is not None
                else None
            )
            description_text_style = (
                caption_style.description_text_style
                if caption_style is not None
                else None
            )
            label_style, label_fields = merge_text_style(
                {"bold": True, "italic": True},
                ["bold", "italic"],
                label_text_style,
            )
            requests.append(
                {
                    "updateTextStyle": {
                        "range": {
                            "startIndex": start,
                            "endIndex": min(label_end, text_end),
                            **tab_kwargs,
                        },
                        "textStyle": label_style,
                        "fields": ",".join(label_fields),
                    }
                }
            )
            if _utf16_len(full) > _utf16_len(label):
                description_style, description_fields = merge_text_style(
                    {"italic": True},
                    ["italic"],
                    description_text_style,
                )
                requests.append(
                    {
                        "updateTextStyle": {
                            "range": {
                                "startIndex": min(label_end, text_end),
                                "endIndex": text_end,
                                **tab_kwargs,
                            },
                            "textStyle": description_style,
                            "fields": ",".join(description_fields),
                        }
                    }
                )
        if kind in ("heading", "paragraph"):
            base_text_style: dict[str, Any] = {}
            base_text_fields: list[str] = []
            if kind == "paragraph":
                if block.get("bold"):
                    base_text_style["bold"] = True
                    base_text_fields.append("bold")
                if block.get("italic"):
                    base_text_style["italic"] = True
                    base_text_fields.append("italic")
            text_style, text_fields = merge_text_style(
                base_text_style,
                base_text_fields,
                block.get("text_style"),
            )
            if text_fields:
                requests.append(
                    {
                        "updateTextStyle": {
                            "range": {
                                "startIndex": start,
                                "endIndex": text_end,
                                **tab_kwargs,
                            },
                            "textStyle": text_style,
                            "fields": ",".join(text_fields),
                        }
                    }
                )
        if kind == "hyperlink_paragraph":
            text_style, text_fields = merge_text_style(
                {}, [], block.get("text_style")
            )
            if text_fields:
                requests.append(
                    {
                        "updateTextStyle": {
                            "range": {
                                "startIndex": start,
                                "endIndex": text_end,
                                **tab_kwargs,
                            },
                            "textStyle": text_style,
                            "fields": ",".join(text_fields),
                        }
                    }
                )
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
    """Expose tab kwargs for callers that build requests alongside this module."""
    return _tab_kwargs(tab_id)


__all__ = [
    "ParagraphWriter",
]
