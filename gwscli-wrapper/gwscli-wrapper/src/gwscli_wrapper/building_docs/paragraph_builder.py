"""Paragraph block authoring (ParagraphBuilder service)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any

from ..reading_docs import GwscliError
from ..writer_common import VALID_ALIGNMENTS
from .hyperlink_builder import HyperlinkBuilder

if TYPE_CHECKING:
    from ..writing_docs import DocumentSession


class ParagraphBuilder:
    """Assembles heading, paragraph, hyperlink, and caption blocks."""

    def __init__(self, session: DocumentSession) -> None:
        self._session = session
        self._hyperlinks = HyperlinkBuilder()

    def add_heading(self, text: str, level: int = 1) -> DocumentSession:
        if not isinstance(text, str) or not text.strip():
            raise GwscliError("heading text must be a non-empty string.")
        if not isinstance(level, int) or level not in (1, 2, 3, 4, 5, 6):
            raise GwscliError("heading level must be an integer from 1 to 6.")
        self._session.blocks.append(
            {"type": "heading", "text": text, "level": level}
        )
        return self._session

    def add_paragraph(
        self,
        text: str,
        *,
        bold: bool = False,
        italic: bool = False,
        alignment: str = "JUSTIFIED",
    ) -> DocumentSession:
        if not isinstance(text, str) or not text:
            raise GwscliError("paragraph text must be a non-empty string.")
        if (
            not isinstance(alignment, str)
            or alignment.upper() not in VALID_ALIGNMENTS
        ):
            raise GwscliError(
                f"alignment must be one of {', '.join(VALID_ALIGNMENTS)}."
            )
        self._session.blocks.append(
            {
                "type": "paragraph",
                "text": text,
                "bold": bool(bold),
                "italic": bool(italic),
                "alignment": alignment.upper(),
            }
        )
        return self._session

    def add_hyperlink(
        self,
        text: str,
        url: str,
        *,
        alignment: str = "START",
    ) -> DocumentSession:
        runs = [self._hyperlinks.build_run(text, url)]
        return self.add_linked_paragraph(runs, alignment=alignment)

    def add_linked_paragraph(
        self,
        runs: Sequence[Any],
        *,
        alignment: str = "JUSTIFIED",
    ) -> DocumentSession:
        if (
            not isinstance(alignment, str)
            or alignment.upper() not in VALID_ALIGNMENTS
        ):
            raise GwscliError(
                f"alignment must be one of {', '.join(VALID_ALIGNMENTS)}."
            )
        normalized = self._hyperlinks.build_runs(runs)
        self._session.blocks.append(
            {
                "type": "hyperlink_paragraph",
                "runs": normalized,
                "alignment": alignment.upper(),
            }
        )
        return self._session

    def add_table_caption(
        self, label: str, description: str = ""
    ) -> DocumentSession:
        return self._add_caption("table_caption", label, description)

    def add_figure_caption(
        self, label: str, description: str = ""
    ) -> DocumentSession:
        return self._add_caption("figure_caption", label, description)

    def _add_caption(
        self, kind: str, label: str, description: str = ""
    ) -> DocumentSession:
        if not isinstance(label, str) or not label.strip():
            raise GwscliError("caption label must be a non-empty string.")
        if not isinstance(description, str):
            raise GwscliError("caption description must be a string.")
        self._session.blocks.append(
            {"type": kind, "label": label, "description": description}
        )
        return self._session


__all__ = [
    "ParagraphBuilder",
]
