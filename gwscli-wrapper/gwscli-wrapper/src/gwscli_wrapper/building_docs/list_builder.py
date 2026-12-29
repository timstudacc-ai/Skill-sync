"""List block authoring (ListBuilder service)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from ..reading_docs import GwscliError
from ..rendering_docs import ListWriter
from ..styles import ListStyle
from .hyperlink_builder import HyperlinkBuilder

if TYPE_CHECKING:
    from ..writing_docs import DocumentSession


def _check_style(value: Any, expected: type, name: str) -> None:
    """Reject style arguments of the wrong value-object type."""
    if value is not None and not isinstance(value, expected):
        raise GwscliError(
            f"{name} must be a {expected.__name__} or None."
        )


class ListBuilder:
    """Assembles bulleted, numbered, and linked-list blocks."""

    def __init__(self, session: DocumentSession) -> None:
        self._session = session
        self._items = ListWriter()
        self._hyperlinks = HyperlinkBuilder()

    def add_bullet_list(
        self,
        items: Sequence[Any],
        *,
        style: ListStyle | None = None,
    ) -> DocumentSession:
        """Append a bulleted list; items are strings or ``(text, suffix)`` pairs."""
        return self._add_list(
            "bullet_list", items, ordered=False, style=style
        )

    def add_numbered_list(
        self,
        items: Sequence[Any],
        *,
        style: ListStyle | None = None,
    ) -> DocumentSession:
        """Append a numbered list; items are strings or ``(text, suffix)`` pairs."""
        return self._add_list(
            "numbered_list", items, ordered=True, style=style
        )

    def add_link_list(
        self,
        items: Sequence[Any],
        *,
        ordered: bool = False,
        style: ListStyle | None = None,
    ) -> DocumentSession:
        """Append a list whose items carry mixed plain and linked runs.

        Each item is a run sequence accepted by ``HyperlinkBuilder.build_runs``.
        """
        if not isinstance(items, (list, tuple)) or not items:
            raise GwscliError("link list items must be a non-empty list.")
        _check_style(style, ListStyle, "style")
        normalized = [
            {"runs": self._hyperlinks.build_runs(item)} for item in items
        ]
        block: dict[str, Any] = {
            "type": "hyperlink_list",
            "ordered": bool(ordered),
            "items": normalized,
        }
        if style is not None:
            block["style"] = style
        self._session.blocks.append(block)
        return self._session

    def _add_list(
        self,
        kind: str,
        items: Sequence[Any],
        *,
        ordered: bool,
        style: ListStyle | None = None,
    ) -> DocumentSession:
        _check_style(style, ListStyle, "style")
        block: dict[str, Any] = {
            "type": kind,
            "items": self._items.normalize_items(items, ordered=ordered),
        }
        if style is not None:
            block["style"] = style
        self._session.blocks.append(block)
        return self._session


__all__ = [
    "ListBuilder",
]
