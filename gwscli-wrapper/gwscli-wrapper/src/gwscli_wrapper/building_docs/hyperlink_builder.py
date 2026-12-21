"""Hyperlink run construction (HyperlinkBuilder base service).

This service knows only how to build a hyperlink. It has no knowledge of
paragraphs, lists, or tables; the structure-specific builders own the block
assembly and call into this base to obtain validated hyperlink runs.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from ..reading_docs import GwscliError


class HyperlinkBuilder:
    """Builds hyperlink runs and nothing else."""

    def build_run(self, text: Any, url: Any) -> dict[str, Any]:
        """Return one validated hyperlink run."""
        if not isinstance(text, str) or not text:
            raise GwscliError("hyperlink text must be a non-empty string.")
        if not isinstance(url, str) or not url.strip():
            raise GwscliError("hyperlink url must be a non-empty string.")
        return {"text": text, "url": url}

    def build_runs(self, runs: Sequence[Any]) -> list[dict[str, Any]]:
        """Return validated runs for a mixed plain/link content sequence."""
        if not isinstance(runs, (list, tuple)) or not runs:
            raise GwscliError("hyperlink runs must be a non-empty list.")
        return [self._build_from(run) for run in runs]

    def _build_from(self, run: Any) -> dict[str, Any]:
        if isinstance(run, str):
            if not run:
                raise GwscliError("hyperlink run text must be a non-empty string.")
            return {"text": run, "url": None}
        if isinstance(run, Mapping):
            text = run.get("text")
            url = run.get("url")
            if url is None:
                if not isinstance(text, str) or not text:
                    raise GwscliError("hyperlink run text must be a non-empty string.")
                return {"text": text, "url": None}
            return self.build_run(text, url)
        if isinstance(run, (list, tuple)) and len(run) == 2:
            return self.build_run(run[0], run[1])
        raise GwscliError(
            "each hyperlink run must be a string, a {text, url} mapping, "
            "or a (text, url) pair."
        )


__all__ = [
    "HyperlinkBuilder",
]
