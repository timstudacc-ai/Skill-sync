"""Hyperlink request compilation (HyperlinkWriter base service).

This service knows only how to turn hyperlink runs into Google Docs
``updateTextStyle`` link requests. It has no knowledge of paragraphs, lists,
or tables; each structure-specific writer computes the range for its own
container and delegates the link request to this base.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from ..writer_common import _tab_kwargs, _utf16_len


class HyperlinkWriter:
    """Compiles hyperlink runs into ``updateTextStyle`` link requests."""

    def compile_runs(
        self,
        runs: Sequence[Mapping[str, Any]],
        start: int,
        text_end: int,
        tab_kwargs: Mapping[str, Any],
    ) -> list[dict[str, Any]]:
        """Return link requests for the linked runs laid out from ``start``."""
        requests: list[dict[str, Any]] = []
        cursor = start
        for run in runs:
            url = run.get("url")
            length = _utf16_len(str(run.get("text", "")))
            if url:
                run_end = min(cursor + length, text_end)
                if run_end > cursor:
                    requests.append(
                        {
                            "updateTextStyle": {
                                "range": {
                                    "startIndex": cursor,
                                    "endIndex": run_end,
                                    **dict(tab_kwargs),
                                },
                                "textStyle": {"link": {"url": url}},
                                "fields": "link",
                            }
                        }
                    )
            cursor += length
        return requests


__all__ = [
    "HyperlinkWriter",
]
