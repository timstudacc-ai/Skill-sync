"""Formatting facade over gwscli-wrapper document blocks."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from gwscli_wrapper.writing_docs import DocumentSession

from .errors import AlnickoReportError
from .house_style import HouseStyle


def _require_non_empty_text(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise AlnickoReportError(f"{name} must be a non-empty string.")
    return value


def _require_caption(caption_label: Any, caption_description: Any) -> None:
    _require_non_empty_text(caption_label, "caption_label")
    _require_non_empty_text(caption_description, "caption_description")


def _require_no_terminal_period(value: str, name: str) -> None:
    if value.rstrip().endswith("."):
        raise AlnickoReportError(
            f"glossary {name} must not end with a terminal period."
        )


def _normalize_glossary_entries(
    entries: Sequence[tuple[str, str]] | Mapping[str, str],
) -> list[list[str]]:
    if isinstance(entries, Mapping):
        raw_entries = list(entries.items())
    elif isinstance(entries, (list, tuple)):
        raw_entries = list(entries)
    else:
        raise AlnickoReportError(
            "glossary entries must be a sequence of term/definition pairs."
        )
    if not raw_entries:
        raise AlnickoReportError("glossary entries must not be empty.")
    rows: list[list[str]] = []
    for index, entry in enumerate(raw_entries, start=1):
        if not isinstance(entry, (list, tuple)) or len(entry) != 2:
            raise AlnickoReportError(
                f"glossary entry {index} must be a term/definition pair."
            )
        term, definition = entry
        _require_non_empty_text(term, f"glossary entry {index} term")
        _require_non_empty_text(definition, f"glossary entry {index} definition")
        _require_no_terminal_period(term, "term")
        _require_no_terminal_period(definition, "definition")
        rows.append([term, definition])
    return rows


class AlnickoReportWriter:
    """Applies Alnicko house formatting while leaving structure to the caller."""

    def __init__(
        self,
        session: DocumentSession,
        *,
        style: HouseStyle = HouseStyle(),
    ) -> None:
        if not isinstance(style, HouseStyle):
            raise AlnickoReportError("style must be a HouseStyle instance.")
        self._session = session
        self._style = style

    @classmethod
    def open(
        cls,
        document_id: str,
        *,
        style: HouseStyle = HouseStyle(),
        start_marker: str | None = None,
        tab_id: str | None = None,
        timeout: float = 30,
        executable: str | None = None,
    ) -> AlnickoReportWriter:
        if not isinstance(style, HouseStyle):
            raise AlnickoReportError("style must be a HouseStyle instance.")
        session = DocumentSession.open(
            document_id,
            start_marker=start_marker,
            tab_id=tab_id,
            timeout=timeout,
            executable=executable,
        )
        return cls(session, style=style)

    def heading(self, text: str, level: int = 1) -> AlnickoReportWriter:
        text_style = self._style.heading_text_style(level)
        self._session.builder.add_heading(
            text,
            level=level,
            text_style=text_style,
        )
        return self

    def paragraph(
        self,
        text: str,
        *,
        alignment: str = "JUSTIFIED",
    ) -> AlnickoReportWriter:
        self._session.builder.add_paragraph(
            text,
            alignment=alignment,
            text_style=self._style.body_text_style,
        )
        return self

    def linked_paragraph(
        self,
        runs: Sequence[Any],
        *,
        alignment: str = "JUSTIFIED",
    ) -> AlnickoReportWriter:
        self._session.builder.add_linked_paragraph(
            runs,
            alignment=alignment,
            text_style=self._style.body_text_style,
        )
        return self

    def data_table(
        self,
        headers: Sequence[str],
        rows: Sequence[Sequence[str]],
        *,
        caption_label: str,
        caption_description: str,
        column_widths: Sequence[float] | None = None,
    ) -> AlnickoReportWriter:
        _require_caption(caption_label, caption_description)
        self._session.builder.add_table_caption(
            caption_label,
            caption_description,
            style=self._style.table_caption_style,
        )
        self._session.builder.add_table(
            headers,
            rows,
            column_widths=column_widths,
            style=self._style.data_table_style,
        )
        return self

    def glossary_table(
        self,
        entries: Sequence[tuple[str, str]] | Mapping[str, str],
        *,
        column_widths: Sequence[float] | None = None,
    ) -> AlnickoReportWriter:
        rows = _normalize_glossary_entries(entries)
        self._session.builder.add_table(
            [],
            rows,
            column_widths=column_widths,
            style=self._style.glossary_table_style,
            header_rows=0,
            first_column_text_style=self._style.glossary_first_column_text_style,
        )
        return self

    def figure(
        self,
        path: str,
        *,
        caption_label: str,
        caption_description: str,
        name: str | None = None,
        alt: str = "",
        max_width_pt: float | None = None,
    ) -> AlnickoReportWriter:
        _require_caption(caption_label, caption_description)
        self._session.builder.add_image(
            path,
            name,
            alt=alt,
            max_width_pt=max_width_pt,
            alignment="CENTER",
        )
        self._session.builder.add_figure_caption(
            caption_label,
            caption_description,
            style=self._style.figure_caption_style,
        )
        return self

    def bullet_list(self, items: Sequence[Any]) -> AlnickoReportWriter:
        self._session.builder.add_bullet_list(
            items,
            style=self._style.bullet_list_style,
        )
        return self

    def numbered_list(self, items: Sequence[Any]) -> AlnickoReportWriter:
        self._session.builder.add_numbered_list(
            items,
            style=self._style.numbered_list_style,
        )
        return self

    def link_list(
        self,
        items: Sequence[Any],
        *,
        ordered: bool = False,
    ) -> AlnickoReportWriter:
        style = (
            self._style.numbered_list_style
            if ordered
            else self._style.bullet_list_style
        )
        self._session.builder.add_link_list(
            items,
            ordered=ordered,
            style=style,
        )
        return self

    def page_break(self) -> AlnickoReportWriter:
        self._session.builder.add_page_break()
        return self

    def save(self) -> dict[str, Any]:
        return self._session.save()

    def verify(self) -> dict[str, bool]:
        return self._session.verify()


__all__ = ["AlnickoReportWriter"]
