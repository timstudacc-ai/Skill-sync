"""Image request compilation (ImageRenderer service)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..writer_common import _tab_kwargs


class ImageRenderer:
    """Stateless service compiling inline-image insert and alignment requests."""

    def structure_insert(
        self,
        block: Mapping[str, Any],
        location: Mapping[str, Any],
    ) -> list[dict[str, Any]]:
        """Build the ``insertInlineImage`` request for one image block."""
        request: dict[str, Any] = {
            "location": dict(location),
            "uri": block["uri"],
        }
        object_size = self._object_size(block)
        if object_size is not None:
            request["objectSize"] = object_size
        return [{"insertInlineImage": request}]

    def compile_alignment(
        self,
        block: Mapping[str, Any],
        start: int,
        end: int,
        tab_id: str | None,
    ) -> list[dict[str, Any]]:
        """Align the image's hosting paragraph; end excludes the paragraph newline."""
        alignment = block.get("alignment")
        if not alignment:
            return []
        return [
            {
                "updateParagraphStyle": {
                    "range": {
                        "startIndex": start,
                        "endIndex": max(start, end - 1),
                        **_tab_kwargs(tab_id),
                    },
                    "paragraphStyle": {"alignment": alignment},
                    "fields": "alignment",
                }
            }
        ]

    @staticmethod
    def _object_size(block: Mapping[str, Any]) -> dict[str, Any] | None:
        """Return Docs objectSize units when both dimensions were resolved."""
        width = block.get("width_pt")
        height = block.get("height_pt")
        if width is None or height is None:
            return None
        return {
            "width": {"magnitude": float(width), "unit": "PT"},
            "height": {"magnitude": float(height), "unit": "PT"},
        }


__all__ = [
    "ImageRenderer",
]
