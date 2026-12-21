"""List block authoring (ListBuilder service)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from ..reading_docs import GwscliError
from ..rendering_docs import ListWriter
from .hyperlink_builder import HyperlinkBuilder

if TYPE_CHECKING:
    from ..writing_docs import DocumentSession


class ListBuilder:
    """Assembles bulleted, numbered, and linked-list blocks."""

    def __init__(self, session: DocumentSession) -> None:
        self._session = session
        self._items = ListWriter()
        self._hyperlinks = HyperlinkBuilder()

    def add_bullet_list(self, items: Sequence[Any]) -> DocumentSession:
        return self._add_list("bullet_list", items, ordered=False)

    def add_numbered_list(self, items: Sequence[Any]) -> DocumentSession:
        return self._add_list("numbered_list", items, ordered=True)

    def add_link_list(
        self,
        items: Sequence[Any],
        *,
        ordered: bool = False,
    ) -> DocumentSession:
        if not isinstance(items, (list, tuple)) or not items:
            raise GwscliError("link list items must be a non-empty list.")
        normalized = [
            {"runs": self._hyperlinks.build_runs(item)} for item in items
        ]
        self._session.blocks.append(
            {
                "type": "hyperlink_list",
                "ordered": bool(ordered),
                "items": normalized,
            }
        )
        return self._session

    def _add_list(
        self,
        kind: str,
        items: Sequence[Any],
        *,
        ordered: bool,
    ) -> DocumentSession:
        self._session.blocks.append(
            {
                "type": kind,
                "items": self._items.normalize_items(items, ordered=ordered),
            }
        )
        return self._session


__all__ = [
    "ListBuilder",
]
