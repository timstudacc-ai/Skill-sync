"""Immutable Alnicko house formatting presets built from wrapper styles."""

from __future__ import annotations

import math
from dataclasses import dataclass

from gwscli_wrapper.styles import (
    BorderStyle,
    CaptionStyle,
    ListStyle,
    ParagraphStyle,
    TableCellStyle,
    TableStyle,
    TextStyle,
)

from .errors import AlnickoReportError

DEFAULT_HEADING_FONT_SIZES = (16.0, 14.0, 12.0, None, None, None)
DEFAULT_BORDER_COLOR = (0.0, 0.0, 0.0)
DEFAULT_HEADER_FILL = (0.85, 0.85, 0.85)
DEFAULT_TABLE_BORDER_WIDTH = 0.5
DEFAULT_BULLET_PRESET = "BULLET_DISC_CIRCLE_SQUARE"
DEFAULT_NUMBERED_PRESET = "NUMBERED_DECIMAL_ALPHA_ROMAN"


def _validate_positive_number(value: object, name: str) -> None:
    if (
        not isinstance(value, (int, float))
        or isinstance(value, bool)
        or not math.isfinite(value)
        or value <= 0
    ):
        raise AlnickoReportError(f"{name} must be a finite number greater than zero.")


@dataclass(frozen=True)
class HouseStyle:
    """House formatting policy for every Alnicko report block."""

    font_family: str | None = None
    body_font_size: float = 11.0
    heading_font_sizes: tuple[float | None, ...] = DEFAULT_HEADING_FONT_SIZES
    caption_font_size: float = 11.0
    table_font_size: float = 10.0

    def __post_init__(self) -> None:
        if self.font_family is not None and (
            not isinstance(self.font_family, str) or not self.font_family.strip()
        ):
            raise AlnickoReportError(
                "font_family must be a non-empty string or None."
            )
        _validate_positive_number(self.body_font_size, "body_font_size")
        _validate_positive_number(self.caption_font_size, "caption_font_size")
        _validate_positive_number(self.table_font_size, "table_font_size")
        sizes = self.heading_font_sizes
        if not isinstance(sizes, tuple) or len(sizes) != 6:
            raise AlnickoReportError(
                "heading_font_sizes must be a tuple of six entries "
                "(Heading 1 through Heading 6)."
            )
        for index, size in enumerate(sizes, start=1):
            if size is not None:
                _validate_positive_number(size, f"heading_font_sizes[{index}]")

    def heading_text_style(self, level: int) -> TextStyle:
        if (
            not isinstance(level, int)
            or isinstance(level, bool)
            or level not in (1, 2, 3, 4, 5, 6)
        ):
            raise AlnickoReportError("heading level must be an integer from 1 to 6.")
        return TextStyle(
            font_family=self.font_family,
            font_size=self.heading_font_sizes[level - 1],
        )

    @property
    def body_text_style(self) -> TextStyle:
        return TextStyle(
            font_family=self.font_family,
            font_size=self.body_font_size,
        )

    @property
    def body_paragraph_style(self) -> ParagraphStyle:
        return ParagraphStyle(alignment="JUSTIFIED")

    @property
    def table_caption_style(self) -> CaptionStyle:
        return CaptionStyle(
            label_text_style=TextStyle(
                font_family=self.font_family,
                font_size=self.caption_font_size,
                bold=True,
                italic=False,
            ),
            description_text_style=TextStyle(
                font_family=self.font_family,
                font_size=self.caption_font_size,
                bold=False,
                italic=False,
            ),
            paragraph_style=ParagraphStyle(
                alignment="START",
                indent_first_line=0.0,
                indent_start=0.0,
            ),
        )

    @property
    def figure_caption_style(self) -> CaptionStyle:
        return CaptionStyle(
            label_text_style=TextStyle(
                font_family=self.font_family,
                font_size=self.caption_font_size,
                bold=True,
                italic=False,
            ),
            description_text_style=TextStyle(
                font_family=self.font_family,
                font_size=self.caption_font_size,
                bold=False,
                italic=False,
            ),
            paragraph_style=ParagraphStyle(
                alignment="CENTER",
                indent_first_line=0.0,
                indent_start=0.0,
            ),
        )

    @property
    def data_table_style(self) -> TableStyle:
        border = BorderStyle(
            width=DEFAULT_TABLE_BORDER_WIDTH,
            color=DEFAULT_BORDER_COLOR,
            dash_style="SOLID",
        )
        cell_paragraph_style = ParagraphStyle(
            alignment="START",
            indent_first_line=0.0,
            indent_start=0.0,
            space_above=0.0,
            space_below=0.0,
        )
        return TableStyle(
            header_text_style=TextStyle(
                font_family=self.font_family,
                font_size=self.table_font_size,
                bold=True,
            ),
            body_text_style=TextStyle(
                font_family=self.font_family,
                font_size=self.table_font_size,
            ),
            header_paragraph_style=cell_paragraph_style,
            body_paragraph_style=cell_paragraph_style,
            header_cell_style=TableCellStyle(
                background_color=DEFAULT_HEADER_FILL,
                border=border,
            ),
            body_cell_style=TableCellStyle(border=border),
            pin_header_row=True,
        )

    @property
    def glossary_table_style(self) -> TableStyle:
        cell_paragraph_style = ParagraphStyle(
            alignment="START",
            indent_first_line=0.0,
            indent_start=0.0,
            space_above=0.0,
            space_below=0.0,
        )
        return TableStyle(
            body_text_style=TextStyle(
                font_family=self.font_family,
                font_size=self.table_font_size,
            ),
            body_paragraph_style=cell_paragraph_style,
            body_cell_style=TableCellStyle(
                border=BorderStyle(
                    width=0.0,
                    color=DEFAULT_BORDER_COLOR,
                    dash_style="SOLID",
                )
            ),
        )

    @property
    def glossary_first_column_text_style(self) -> TextStyle:
        return TextStyle(
            font_family=self.font_family,
            font_size=self.table_font_size,
            bold=True,
        )

    def _list_style(self, preset: str) -> ListStyle:
        return ListStyle(
            preset=preset,
            text_style=TextStyle(
                font_family=self.font_family,
                font_size=self.body_font_size,
            ),
        )

    @property
    def bullet_list_style(self) -> ListStyle:
        return self._list_style(DEFAULT_BULLET_PRESET)

    @property
    def numbered_list_style(self) -> ListStyle:
        return self._list_style(DEFAULT_NUMBERED_PRESET)


__all__ = ["HouseStyle"]
