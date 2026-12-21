"""Shared constants and pure helpers for the formatted document writer.

This module owns the small building blocks used by the feature modules
(``writer_paragraphs``, ``writer_lists``, ``writer_tables``) so those
modules never import each other and never create a circular import back
into ``document_writer``. Only :func:`_require_session` touches
``DocumentSession``, and it does so through a deferred import.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .reading_docs import GwscliError

BULLET_PRESET = "BULLET_DISC_CIRCLE_SQUARE"
NUMBERED_PRESET = "NUMBERED_DECIMAL_ALPHA_ROMAN"
HEADER_FILL = {"red": 0.85, "green": 0.85, "blue": 0.85}
BLACK_RGB = {"red": 0.0, "green": 0.0, "blue": 0.0}
VALID_ALIGNMENTS = ("START", "CENTER", "END", "JUSTIFIED")


def _utf16_len(text: str) -> int:
    """Return the length of text in UTF-16 code units (Docs index units)."""
    return len(text.encode("utf-16-le")) // 2


def _segment_end(elements: Any) -> int:
    """Return the end index of the body segment (the terminal newline)."""
    endings = [
        element["endIndex"]
        for element in elements
        if isinstance(element, Mapping) and isinstance(element.get("endIndex"), int)
    ]
    if not endings:
        raise GwscliError("Document body has no endIndex; cannot locate the segment end.")
    return max(endings)


def _clamp_to_segment(elements: Any, start: int, end: int) -> int:
    """Clamp a deletion end to the last deletable index of the segment."""
    clamped = min(end, _segment_end(elements) - 1)
    return max(start, clamped)


def _paragraph_text(paragraph: Any) -> str:
    if not isinstance(paragraph, Mapping):
        return ""
    parts: list[str] = []
    for element in paragraph.get("elements", []) or []:
        if not isinstance(element, Mapping):
            continue
        run = element.get("textRun")
        if isinstance(run, Mapping) and isinstance(run.get("content"), str):
            parts.append(run["content"])
    return "".join(parts)


def _strip_indices(node: Any) -> Any:
    if isinstance(node, Mapping):
        return {
            key: _strip_indices(value)
            for key, value in node.items()
            if key not in {"startIndex", "endIndex"}
        }
    if isinstance(node, list):
        return [_strip_indices(item) for item in node]
    return node


def _require_session(document: Any) -> Any:
    """Return the session or raise; deferred import avoids a cycle."""
    from .writing_docs import DocumentSession

    if not isinstance(document, DocumentSession):
        raise GwscliError("document must be created with new_document().")
    return document


def _tab_kwargs(tab_id: str | None) -> dict[str, str]:
    return {"tabId": tab_id} if tab_id else {}


def _caption_full_text(block: Mapping[str, Any]) -> str:
    label = block.get("label", "")
    description = block.get("description", "")
    if description:
        return f"{label} - {description}"
    return str(label)


def _hyperlink_runs_text(runs: Any) -> str:
    """Return the plain text of a hyperlink run sequence."""
    return "".join(str(run.get("text", "")) for run in runs or [])


def _block_paragraph_specs(block: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Expand one block into one or more plain paragraph insertions."""
    kind = block.get("type")
    if kind == "heading":
        return [{"text": str(block["text"]), "style": f"HEADING_{block['level']}", "alignment": None}]
    if kind == "paragraph":
        return [
            {
                "text": str(block["text"]),
                "style": "NORMAL_TEXT",
                "alignment": block.get("alignment", "JUSTIFIED"),
            }
        ]
    if kind == "hyperlink_paragraph":
        return [
            {
                "text": _hyperlink_runs_text(block["runs"]),
                "style": "NORMAL_TEXT",
                "alignment": block.get("alignment"),
            }
        ]
    if kind == "hyperlink_list":
        return [
            {
                "text": _hyperlink_runs_text(item["runs"]),
                "style": "NORMAL_TEXT",
                "alignment": None,
            }
            for item in block["items"]
        ]
    if kind in ("table_caption", "figure_caption"):
        alignment = "START" if kind == "table_caption" else "CENTER"
        return [{"text": _caption_full_text(block), "style": "NORMAL_TEXT", "alignment": alignment}]
    if kind in ("bullet_list", "numbered_list"):
        specs = []
        for item in block["items"]:
            text = item["text"] + (item["suffix"] or "")
            specs.append({"text": text, "style": "NORMAL_TEXT", "alignment": None})
        return specs
    return []


__all__ = [
    "BLACK_RGB",
    "BULLET_PRESET",
    "HEADER_FILL",
    "NUMBERED_PRESET",
    "VALID_ALIGNMENTS",
    "_block_paragraph_specs",
    "_caption_full_text",
    "_clamp_to_segment",
    "_hyperlink_runs_text",
    "_paragraph_text",
    "_require_session",
    "_segment_end",
    "_strip_indices",
    "_tab_kwargs",
    "_utf16_len",
]
