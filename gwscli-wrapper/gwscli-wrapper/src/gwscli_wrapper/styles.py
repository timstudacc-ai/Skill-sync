"""Validated immutable formatting value objects for the document writer."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from .reading_docs import GwscliError

VALID_ALIGNMENTS = ("START", "CENTER", "END", "JUSTIFIED")
VALID_DASH_STYLES = ("SOLID", "DOT", "DASH")
VALID_CONTENT_ALIGNMENTS = ("TOP", "MIDDLE", "BOTTOM")
VALID_LIST_PRESETS = (
    "BULLET_DISC_CIRCLE_SQUARE",
    "BULLET_DIAMONDX_ARROW3D_SQUARE",
    "BULLET_CHECKBOX",
    "BULLET_ARROW_DIAMOND_DISC",
    "BULLET_STAR_CIRCLE_SQUARE",
    "BULLET_ARROW3D_CIRCLE_SQUARE",
    "BULLET_LEFTTRIANGLE_DIAMOND_DISC",
    "BULLET_DIAMONDX_HOLLOWDIAMOND_SQUARE",
    "BULLET_DIAMOND_CIRCLE_SQUARE",
    "NUMBERED_DECIMAL_ALPHA_ROMAN",
    "NUMBERED_DECIMAL_ALPHA_ROMAN_PARENS",
    "NUMBERED_DECIMAL_NESTED",
    "NUMBERED_UPPERALPHA_ALPHA_ROMAN",
    "NUMBERED_UPPERROMAN_UPPERALPHA_DECIMAL",
    "NUMBERED_ZERODECIMAL_ALPHA_ROMAN",
)


def _is_number(value: Any) -> bool:
    """Accept finite numeric values, excluding booleans."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _validate_number(
    value: Any,
    name: str,
    *,
    positive: bool = False,
    non_negative: bool = False,
) -> None:
    """Reject non-finite values and optionally enforce a lower bound."""
    if not _is_number(value) or not math.isfinite(value):
        raise GwscliError(f"{name} must be a finite number.")
    if positive and value <= 0:
        raise GwscliError(f"{name} must be greater than zero.")
    if non_negative and value < 0:
        raise GwscliError(f"{name} must be non-negative.")


def _validate_color(value: Any, name: str) -> tuple[float, float, float]:
    """Return a validated RGB triple in the 0..1 range used by Docs colors."""
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise GwscliError(f"{name} must be an RGB triple of three numbers.")
    components: list[float] = []
    for component in value:
        if not _is_number(component) or not math.isfinite(component):
            raise GwscliError(f"{name} components must be finite numbers.")
        if component < 0 or component > 1:
            raise GwscliError(f"{name} components must be between 0 and 1.")
        components.append(float(component))
    return (components[0], components[1], components[2])


def _validate_bool_or_none(value: Any, name: str) -> None:
    """Require a boolean or ``None`` for tri-state formatting overrides."""
    if value is not None and not isinstance(value, bool):
        raise GwscliError(f"{name} must be a boolean or None.")


def _validate_optional_type(value: Any, expected: type, name: str) -> None:
    """Require an instance of ``expected`` or ``None``."""
    if value is not None and not isinstance(value, expected):
        raise GwscliError(f"{name} must be a {expected.__name__} or None.")


@dataclass(frozen=True)
class TextStyle:
    """Optional per-block text overrides.

    ``None`` fields leave the writer default in place. Sizes are points and
    colors are RGB triples in 0..1. ``font_weight`` requires ``font_family``
    because Docs stores weight only inside ``weightedFontFamily``.
    """

    font_family: str | None = None
    font_weight: int | None = None
    font_size: float | None = None
    bold: bool | None = None
    italic: bool | None = None
    underline: bool | None = None
    strikethrough: bool | None = None
    foreground_color: tuple[float, float, float] | None = None
    background_color: tuple[float, float, float] | None = None

    def __post_init__(self) -> None:
        if self.font_family is not None and (
            not isinstance(self.font_family, str) or not self.font_family.strip()
        ):
            raise GwscliError("TextStyle.font_family must be a non-empty string.")
        if self.font_weight is not None:
            if self.font_family is None:
                raise GwscliError(
                    "TextStyle.font_weight requires TextStyle.font_family."
                )
            if (
                not isinstance(self.font_weight, int)
                or isinstance(self.font_weight, bool)
                or self.font_weight not in range(100, 1000, 100)
            ):
                raise GwscliError(
                    "TextStyle.font_weight must be an integer from 100 to 900 "
                    "in increments of 100."
                )
        if self.font_size is not None:
            _validate_number(
                self.font_size, "TextStyle.font_size", positive=True
            )
        for name in ("bold", "italic", "underline", "strikethrough"):
            _validate_bool_or_none(getattr(self, name), f"TextStyle.{name}")
        if self.foreground_color is not None:
            object.__setattr__(
                self,
                "foreground_color",
                _validate_color(
                    self.foreground_color, "TextStyle.foreground_color"
                ),
            )
        if self.background_color is not None:
            object.__setattr__(
                self,
                "background_color",
                _validate_color(
                    self.background_color, "TextStyle.background_color"
                ),
            )


@dataclass(frozen=True)
class ParagraphStyle:
    """Optional paragraph overrides; lengths are in points.

    ``alignment`` accepts START, CENTER, END, or JUSTIFIED and is normalized
    to uppercase. ``None`` fields preserve the default alignment and spacing.
    """

    alignment: str | None = None
    indent_first_line: float | None = None
    indent_start: float | None = None
    indent_end: float | None = None
    space_above: float | None = None
    space_below: float | None = None
    line_spacing: float | None = None

    def __post_init__(self) -> None:
        if self.alignment is not None:
            if (
                not isinstance(self.alignment, str)
                or self.alignment.upper() not in VALID_ALIGNMENTS
            ):
                raise GwscliError(
                    "ParagraphStyle.alignment must be one of "
                    f"{', '.join(VALID_ALIGNMENTS)}."
                )
            object.__setattr__(self, "alignment", self.alignment.upper())
        for name in ("indent_first_line", "indent_end"):
            value = getattr(self, name)
            if value is not None:
                _validate_number(value, f"ParagraphStyle.{name}")
        if self.indent_start is not None:
            _validate_number(
                self.indent_start,
                "ParagraphStyle.indent_start",
                non_negative=True,
            )
        for name in ("space_above", "space_below"):
            value = getattr(self, name)
            if value is not None:
                _validate_number(
                    value, f"ParagraphStyle.{name}", non_negative=True
                )
        if self.line_spacing is not None:
            _validate_number(
                self.line_spacing,
                "ParagraphStyle.line_spacing",
                positive=True,
            )


@dataclass(frozen=True)
class BorderStyle:
    """Border width (pt), RGB color (0..1), and dash style for a table cell."""

    width: float = 0.0
    color: tuple[float, float, float] = (0.0, 0.0, 0.0)
    dash_style: str = "SOLID"

    def __post_init__(self) -> None:
        _validate_number(
            self.width, "BorderStyle.width", non_negative=True
        )
        object.__setattr__(
            self, "color", _validate_color(self.color, "BorderStyle.color")
        )
        if (
            not isinstance(self.dash_style, str)
            or self.dash_style not in VALID_DASH_STYLES
        ):
            raise GwscliError(
                "BorderStyle.dash_style must be one of "
                f"{', '.join(VALID_DASH_STYLES)}."
            )


@dataclass(frozen=True)
class TableCellStyle:
    """Optional table-cell overrides.

    ``border`` applies to all four sides before per-side borders; ``None``
    leaves the base fill/borders untouched, because Docs cannot represent an
    explicit "no fill" background.
    """

    background_color: tuple[float, float, float] | None = None
    border: BorderStyle | None = None
    border_top: BorderStyle | None = None
    border_bottom: BorderStyle | None = None
    border_left: BorderStyle | None = None
    border_right: BorderStyle | None = None
    padding_top: float | None = None
    padding_bottom: float | None = None
    padding_left: float | None = None
    padding_right: float | None = None
    content_alignment: str | None = None

    def __post_init__(self) -> None:
        if self.background_color is not None:
            object.__setattr__(
                self,
                "background_color",
                _validate_color(
                    self.background_color, "TableCellStyle.background_color"
                ),
            )
        for name in (
            "border",
            "border_top",
            "border_bottom",
            "border_left",
            "border_right",
        ):
            _validate_optional_type(
                getattr(self, name), BorderStyle, f"TableCellStyle.{name}"
            )
        for name in (
            "padding_top",
            "padding_bottom",
            "padding_left",
            "padding_right",
        ):
            value = getattr(self, name)
            if value is not None:
                _validate_number(
                    value, f"TableCellStyle.{name}", non_negative=True
                )
        if self.content_alignment is not None:
            if (
                not isinstance(self.content_alignment, str)
                or self.content_alignment not in VALID_CONTENT_ALIGNMENTS
            ):
                raise GwscliError(
                    "TableCellStyle.content_alignment must be one of "
                    f"{', '.join(VALID_CONTENT_ALIGNMENTS)}."
                )


@dataclass(frozen=True)
class TableStyle:
    """Optional text, paragraph, cell, row-height, and pinning overrides.

    ``pin_header_row=None`` keeps the default pinned header; ``False`` leaves
    header rows unpinned. Header styles apply only when ``header_rows=1``.
    """

    header_text_style: TextStyle | None = None
    body_text_style: TextStyle | None = None
    header_paragraph_style: ParagraphStyle | None = None
    body_paragraph_style: ParagraphStyle | None = None
    header_cell_style: TableCellStyle | None = None
    body_cell_style: TableCellStyle | None = None
    header_row_min_height: float | None = None
    pin_header_row: bool | None = None

    def __post_init__(self) -> None:
        for name, expected in (
            ("header_text_style", TextStyle),
            ("body_text_style", TextStyle),
            ("header_paragraph_style", ParagraphStyle),
            ("body_paragraph_style", ParagraphStyle),
            ("header_cell_style", TableCellStyle),
            ("body_cell_style", TableCellStyle),
        ):
            _validate_optional_type(
                getattr(self, name), expected, f"TableStyle.{name}"
            )
        if self.header_row_min_height is not None:
            _validate_number(
                self.header_row_min_height,
                "TableStyle.header_row_min_height",
                positive=True,
            )
        _validate_bool_or_none(
            self.pin_header_row, "TableStyle.pin_header_row"
        )


@dataclass(frozen=True)
class CaptionStyle:
    """Optional caption overrides for the label, description, and paragraph.

    Defaults keep labels bold+italic and descriptions italic; set a field's
    style to ``False`` explicitly to turn a default emphasis off.
    """

    label_text_style: TextStyle | None = None
    description_text_style: TextStyle | None = None
    paragraph_style: ParagraphStyle | None = None

    def __post_init__(self) -> None:
        for name, expected in (
            ("label_text_style", TextStyle),
            ("description_text_style", TextStyle),
            ("paragraph_style", ParagraphStyle),
        ):
            _validate_optional_type(
                getattr(self, name), expected, f"CaptionStyle.{name}"
            )


@dataclass(frozen=True)
class ListStyle:
    """Optional list bullet preset and per-item text/paragraph overrides."""

    preset: str | None = None
    text_style: TextStyle | None = None
    paragraph_style: ParagraphStyle | None = None

    def __post_init__(self) -> None:
        if self.preset is not None:
            if (
                not isinstance(self.preset, str)
                or self.preset not in VALID_LIST_PRESETS
            ):
                raise GwscliError(
                    "ListStyle.preset is not a supported Docs bullet preset."
                )
        for name, expected in (
            ("text_style", TextStyle),
            ("paragraph_style", ParagraphStyle),
        ):
            _validate_optional_type(
                getattr(self, name), expected, f"ListStyle.{name}"
            )


__all__ = [
    "BorderStyle",
    "CaptionStyle",
    "ListStyle",
    "ParagraphStyle",
    "TableCellStyle",
    "TableStyle",
    "TextStyle",
]
