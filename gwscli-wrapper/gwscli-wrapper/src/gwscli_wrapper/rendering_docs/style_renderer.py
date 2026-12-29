"""Pure conversion helpers from style value objects to Docs JSON fragments."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from ..styles import BorderStyle, ParagraphStyle, TableCellStyle, TextStyle

# TODO: split this into table/paragraph/text style renderers composed by a
# main renderer to make future style extensions easier to maintain.
# Field-mask order is fixed so equivalent calls render byte-identically.
TEXT_STYLE_FIELD_ORDER = (
    "bold",
    "italic",
    "underline",
    "strikethrough",
    "fontSize",
    "weightedFontFamily",
    "foregroundColor",
    "backgroundColor",
)
PARAGRAPH_STYLE_FIELD_ORDER = (
    "namedStyleType",
    "alignment",
    "indentStart",
    "indentFirstLine",
    "indentEnd",
    "spaceAbove",
    "spaceBelow",
    "lineSpacing",
)
TABLE_CELL_STYLE_FIELD_ORDER = (
    "borderTop",
    "borderBottom",
    "borderLeft",
    "borderRight",
    "backgroundColor",
    "paddingTop",
    "paddingBottom",
    "paddingLeft",
    "paddingRight",
    "contentAlignment",
)


def dimension(value: float) -> dict[str, Any]:
    """Wrap a point measurement in the Docs dimension object."""
    return {"magnitude": value, "unit": "PT"}


def rgb_color(color: tuple[float, float, float]) -> dict[str, float]:
    """Convert an RGB triple into the Docs ``rgbColor`` object."""
    red, green, blue = color
    return {"red": red, "green": green, "blue": blue}


def color_style(color: tuple[float, float, float]) -> dict[str, Any]:
    """Wrap an RGB triple in the nested Docs optionalColor shape."""
    return {"color": {"rgbColor": rgb_color(color)}}


def border_json(border: BorderStyle) -> dict[str, Any]:
    """Convert a validated border style into a Docs border object."""
    return {
        "color": {"color": {"rgbColor": rgb_color(border.color)}},
        "width": dimension(border.width),
        "dashStyle": border.dash_style,
    }


def _ordered(
    values: Mapping[str, Any], order: Sequence[str]
) -> tuple[dict[str, Any], list[str]]:
    """Return a style object and its field mask in the canonical field order."""
    style: dict[str, Any] = {}
    fields: list[str] = []
    for field in order:
        if field in values:
            style[field] = values[field]
            fields.append(field)
    return style, fields


def _text_style_values(text_style: TextStyle) -> dict[str, Any]:
    """Collect only the non-None overrides from a ``TextStyle``.

    ``font_weight`` is nested under ``weightedFontFamily`` only when a font
    family is also set, because the Docs API rejects a weight without a family.
    """
    values: dict[str, Any] = {}
    for field in ("bold", "italic", "underline", "strikethrough"):
        value = getattr(text_style, field)
        if value is not None:
            values[field] = value
    if text_style.font_size is not None:
        values["fontSize"] = dimension(text_style.font_size)
    if text_style.font_family is not None:
        family: dict[str, Any] = {"fontFamily": text_style.font_family}
        if text_style.font_weight is not None:
            family["weight"] = text_style.font_weight
        values["weightedFontFamily"] = family
    if text_style.foreground_color is not None:
        values["foregroundColor"] = color_style(text_style.foreground_color)
    if text_style.background_color is not None:
        values["backgroundColor"] = color_style(text_style.background_color)
    return values


def _paragraph_style_values(
    paragraph_style: ParagraphStyle,
) -> dict[str, Any]:
    """Collect only the non-None overrides from a ``ParagraphStyle``."""
    values: dict[str, Any] = {}
    if paragraph_style.alignment is not None:
        values["alignment"] = paragraph_style.alignment
    if paragraph_style.indent_start is not None:
        values["indentStart"] = dimension(paragraph_style.indent_start)
    if paragraph_style.indent_first_line is not None:
        values["indentFirstLine"] = dimension(paragraph_style.indent_first_line)
    if paragraph_style.indent_end is not None:
        values["indentEnd"] = dimension(paragraph_style.indent_end)
    if paragraph_style.space_above is not None:
        values["spaceAbove"] = dimension(paragraph_style.space_above)
    if paragraph_style.space_below is not None:
        values["spaceBelow"] = dimension(paragraph_style.space_below)
    if paragraph_style.line_spacing is not None:
        values["lineSpacing"] = paragraph_style.line_spacing
    return values


def merge_text_style(
    base_style: Mapping[str, Any] | None,
    base_fields: Sequence[str],
    text_style: TextStyle | None,
) -> tuple[dict[str, Any], list[str]]:
    """Merge text-style overrides onto a base style, returning style and field mask.

    ``None`` or an override with no set fields returns the base unchanged so
    writer defaults stay byte-identical.
    """
    base = dict(base_style or {})
    fields = list(base_fields)
    if text_style is None:
        return base, fields
    overrides = _text_style_values(text_style)
    if not overrides:
        return base, fields
    values = dict(base)
    values.update(overrides)
    return _ordered(values, TEXT_STYLE_FIELD_ORDER)


def merge_paragraph_style(
    base_style: Mapping[str, Any] | None,
    base_fields: Sequence[str],
    paragraph_style: ParagraphStyle | None,
) -> tuple[dict[str, Any], list[str]]:
    """Merge paragraph-style overrides onto a base style, returning style and mask."""
    base = dict(base_style or {})
    fields = list(base_fields)
    if paragraph_style is None:
        return base, fields
    overrides = _paragraph_style_values(paragraph_style)
    if not overrides:
        return base, fields
    values = dict(base)
    values.update(overrides)
    return _ordered(values, PARAGRAPH_STYLE_FIELD_ORDER)


def merge_table_cell_style(
    base_style: Mapping[str, Any] | None,
    base_fields: Sequence[str],
    cell_style: TableCellStyle | None,
) -> tuple[dict[str, Any], list[str]]:
    """Merge cell-style overrides onto a base style, returning style and mask.

    A shared ``border`` sets all four sides first; per-side borders then
    override it. ``background_color=None`` leaves the base fill (for example
    the header fill) in place because the API has no "no fill" value.
    """
    base = dict(base_style or {})
    fields = list(base_fields)
    if cell_style is None:
        return base, fields
    values = dict(base)
    changed = False
    if cell_style.background_color is not None:
        values["backgroundColor"] = color_style(cell_style.background_color)
        changed = True
    if cell_style.border is not None:
        values["borderTop"] = border_json(cell_style.border)
        values["borderBottom"] = border_json(cell_style.border)
        values["borderLeft"] = border_json(cell_style.border)
        values["borderRight"] = border_json(cell_style.border)
        changed = True
    for field, border in (
        ("borderTop", cell_style.border_top),
        ("borderBottom", cell_style.border_bottom),
        ("borderLeft", cell_style.border_left),
        ("borderRight", cell_style.border_right),
    ):
        if border is not None:
            values[field] = border_json(border)
            changed = True
    for field, value in (
        ("paddingTop", cell_style.padding_top),
        ("paddingBottom", cell_style.padding_bottom),
        ("paddingLeft", cell_style.padding_left),
        ("paddingRight", cell_style.padding_right),
    ):
        if value is not None:
            values[field] = dimension(value)
            changed = True
    if cell_style.content_alignment is not None:
        values["contentAlignment"] = cell_style.content_alignment
        changed = True
    if not changed:
        return base, fields
    return _ordered(values, TABLE_CELL_STYLE_FIELD_ORDER)


__all__ = [
    "PARAGRAPH_STYLE_FIELD_ORDER",
    "TABLE_CELL_STYLE_FIELD_ORDER",
    "TEXT_STYLE_FIELD_ORDER",
    "border_json",
    "color_style",
    "dimension",
    "merge_paragraph_style",
    "merge_table_cell_style",
    "merge_text_style",
    "rgb_color",
]
