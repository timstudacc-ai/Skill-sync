"""Offline tests for the formatting style API and renderers."""

import dataclasses
import json
import unittest
from unittest.mock import patch

from gwscli_wrapper.reading_docs import GwscliError
from gwscli_wrapper.rendering_docs import ListWriter, ParagraphWriter
from gwscli_wrapper.rendering_docs.style_renderer import (
    border_json,
    color_style,
    dimension,
)
from gwscli_wrapper.styles import (
    BorderStyle,
    CaptionStyle,
    ListStyle,
    ParagraphStyle,
    TableCellStyle,
    TableStyle,
    TextStyle,
)
from gwscli_wrapper.writer_common import (
    BLACK_RGB,
    BULLET_PRESET,
    HEADER_FILL,
    NUMBERED_PRESET,
)

from test_document_writer import (
    _paragraph,
    _table_element,
    after_delete,
    base_elements,
    generated_elements,
    open_session,
    payload_with,
    run_result,
)


def _opaque_border(width):
    return {
        "color": {"color": {"rgbColor": dict(BLACK_RGB)}},
        "width": {"magnitude": width, "unit": "PT"},
        "dashStyle": "SOLID",
    }


def _cell_ref(table_start, row, column, tab_kwargs=None):
    kwargs = dict(tab_kwargs or {})
    return {
        "tableCellLocation": {
            "tableStartLocation": {"index": table_start, **kwargs},
            "rowIndex": row,
            "columnIndex": column,
        },
        "rowSpan": 1,
        "columnSpan": 1,
    }


def _table_block(headers=None, rows=None, **overrides):
    block = {
        "type": "table",
        "headers": ["H1", "H2"] if headers is None else headers,
        "rows": [["a", "b"]] if rows is None else rows,
    }
    block.update(overrides)
    return block


def _compile_table(block, table=None, usable_width_pt=400.0):
    session, _ = open_session()
    table = table if table is not None else _table_element(
        1, [["", ""], ["", ""]]
    )
    table_fill = []
    table_styles = []
    session.renderer.tables.compile_fill(
        table,
        block,
        table_fill,
        table_styles,
        tab_id=None,
        usable_width_pt=usable_width_pt,
    )
    return table_fill, table_styles


class TextStyleTests(unittest.TestCase):
    def test_frozen_and_equality(self):
        style = TextStyle(bold=True, font_size=11)
        self.assertEqual(style, TextStyle(bold=True, font_size=11))
        with self.assertRaises(dataclasses.FrozenInstanceError):
            style.bold = False

    def test_valid_font_fields_and_independent_bold_weight(self):
        style = TextStyle(
            font_family="Arial",
            font_weight=700,
            font_size=11,
            bold=True,
        )
        self.assertEqual(style.font_weight, 700)
        self.assertTrue(style.bold)

    def test_font_validation(self):
        with self.assertRaisesRegex(GwscliError, "font_family"):
            TextStyle(font_family=" ")
        with self.assertRaisesRegex(GwscliError, "font_weight"):
            TextStyle(font_weight=700)
        for bad in (50, 150, 1000, True, "700"):
            with self.subTest(weight=bad):
                with self.assertRaisesRegex(GwscliError, "font_weight"):
                    TextStyle(font_family="Arial", font_weight=bad)
        for bad in (0, -1, float("nan"), float("inf"), True, "11"):
            with self.subTest(size=bad):
                with self.assertRaisesRegex(GwscliError, "font_size"):
                    TextStyle(font_size=bad)

    def test_boolean_fields_are_tristate(self):
        self.assertIsNone(TextStyle().bold)
        self.assertFalse(TextStyle(bold=False).bold)
        self.assertTrue(TextStyle(bold=True).bold)
        with self.assertRaisesRegex(GwscliError, "bold"):
            TextStyle(bold="yes")

    def test_color_normalization_and_validation(self):
        style = TextStyle(
            foreground_color=[0, 0.5, 1],
            background_color=(0.25, 0.5, 0.75),
        )
        self.assertEqual(style.foreground_color, (0.0, 0.5, 1.0))
        self.assertEqual(style.background_color, (0.25, 0.5, 0.75))
        self.assertIsInstance(style.foreground_color[0], float)
        for bad in (
            "red",
            b"rgb",
            (0.1, 0.2),
            (0.1, 0.2, 0.3, 0.4),
            (0.1, 0.2, 1.1),
            (0.1, -0.1, 0.2),
            (0.1, True, 0.2),
            (0.1, float("nan"), 0.2),
            (0.1, float("inf"), 0.2),
        ):
            with self.subTest(color=bad):
                with self.assertRaisesRegex(GwscliError, "foreground_color"):
                    TextStyle(foreground_color=bad)


class ParagraphStyleTests(unittest.TestCase):
    def test_hanging_indents_and_normalization(self):
        style = ParagraphStyle(
            alignment="start",
            indent_first_line=-18,
            indent_end=-2.5,
            indent_start=36,
            space_above=10,
            space_below=4,
            line_spacing=115,
        )
        self.assertEqual(style.alignment, "START")
        self.assertEqual(style.indent_first_line, -18)

    def test_validation(self):
        for bad in (float("nan"), float("inf"), True, "1"):
            with self.subTest(value=bad):
                with self.assertRaises(GwscliError):
                    ParagraphStyle(indent_start=bad)
        with self.assertRaisesRegex(GwscliError, "indent_start"):
            ParagraphStyle(indent_start=-1)
        with self.assertRaisesRegex(GwscliError, "alignment"):
            ParagraphStyle(alignment="SIDEWAYS")
        with self.assertRaisesRegex(GwscliError, "space_above"):
            ParagraphStyle(space_above=-1)
        for bad in (float("nan"), float("inf")):
            with self.subTest(space=bad):
                with self.assertRaisesRegex(GwscliError, "space_above"):
                    ParagraphStyle(space_above=bad)
        with self.assertRaisesRegex(GwscliError, "space_below"):
            ParagraphStyle(space_below=-1)
        for bad in (0, -5, float("inf")):
            with self.subTest(line_spacing=bad):
                with self.assertRaisesRegex(GwscliError, "line_spacing"):
                    ParagraphStyle(line_spacing=bad)


class BorderAndCellStyleTests(unittest.TestCase):
    def test_border_defaults_and_validation(self):
        border = BorderStyle()
        self.assertEqual(border.width, 0.0)
        self.assertEqual(border.color, (0.0, 0.0, 0.0))
        self.assertEqual(border.dash_style, "SOLID")
        with self.assertRaisesRegex(GwscliError, "width"):
            BorderStyle(width=-1)
        with self.assertRaisesRegex(GwscliError, "dash_style"):
            BorderStyle(dash_style="DASHED")

    def test_cell_style_validation_and_nested_types(self):
        cell = TableCellStyle(
            background_color=[1, 0, 0],
            border=BorderStyle(width=0.5),
            padding_left=4,
            content_alignment="MIDDLE",
        )
        self.assertEqual(cell.background_color, (1.0, 0.0, 0.0))
        with self.assertRaisesRegex(GwscliError, "border"):
            TableCellStyle(border="thin")
        with self.assertRaisesRegex(GwscliError, "padding_top"):
            TableCellStyle(padding_top=-1)
        with self.assertRaisesRegex(GwscliError, "content_alignment"):
            TableCellStyle(content_alignment="CENTER")


class CompositeStyleTests(unittest.TestCase):
    def test_table_style_validation(self):
        with self.assertRaisesRegex(GwscliError, "header_text_style"):
            TableStyle(header_text_style="bold")
        with self.assertRaisesRegex(GwscliError, "header_row_min_height"):
            TableStyle(header_row_min_height=0)
        for bad in (float("nan"), float("inf")):
            with self.subTest(height=bad):
                with self.assertRaisesRegex(GwscliError, "header_row_min_height"):
                    TableStyle(header_row_min_height=bad)
        with self.assertRaisesRegex(GwscliError, "pin_header_row"):
            TableStyle(pin_header_row="yes")

    def test_caption_and_list_style_validation(self):
        with self.assertRaisesRegex(GwscliError, "label_text_style"):
            CaptionStyle(label_text_style="bold")
        with self.assertRaisesRegex(GwscliError, "preset"):
            ListStyle(preset="NOT_A_PRESET")
        with self.assertRaisesRegex(GwscliError, "text_style"):
            ListStyle(text_style="bold")


class BuilderStyleTests(unittest.TestCase):
    def setUp(self):
        self.session, _ = open_session()
        self.builder = self.session.builder

    def test_rejects_wrong_style_types(self):
        cases = [
            lambda: self.builder.add_heading("H", text_style="x"),
            lambda: self.builder.add_heading("H", paragraph_style="x"),
            lambda: self.builder.add_paragraph("P", text_style="x"),
            lambda: self.builder.add_paragraph("P", paragraph_style="x"),
            lambda: self.builder.add_hyperlink("L", "https://x", text_style="x"),
            lambda: self.builder.add_linked_paragraph(["L"], paragraph_style="x"),
            lambda: self.builder.add_table_caption("T", style="x"),
            lambda: self.builder.add_figure_caption("F", style="x"),
            lambda: self.builder.add_bullet_list(["a"], style="x"),
            lambda: self.builder.add_numbered_list(["a"], style="x"),
            lambda: self.builder.add_link_list(["a"], style="x"),
            lambda: self.builder.add_table(["H"], [["a"]], style="x"),
            lambda: self.builder.add_table(
                [],
                [["a", "b"]],
                header_rows=0,
                first_column_text_style="x",
            ),
        ]
        for case in cases:
            with self.subTest(case=case):
                with self.assertRaisesRegex(GwscliError, "must be a"):
                    case()

    def test_style_free_blocks_unchanged(self):
        self.builder.add_heading("H", level=2)
        self.builder.add_paragraph("P")
        self.builder.add_hyperlink("L", "https://x")
        self.builder.add_table_caption("T", "D")
        self.builder.add_bullet_list(["a"])
        self.builder.add_table(["H"], [["a"]])
        self.assertEqual(
            self.session.blocks,
            [
                {"type": "heading", "text": "H", "level": 2},
                {
                    "type": "paragraph",
                    "text": "P",
                    "bold": False,
                    "italic": False,
                    "alignment": "JUSTIFIED",
                },
                {
                    "type": "hyperlink_paragraph",
                    "runs": [{"text": "L", "url": "https://x"}],
                    "alignment": "START",
                },
                {
                    "type": "table_caption",
                    "label": "T",
                    "description": "D",
                },
                {
                    "type": "bullet_list",
                    "items": [{"text": "a", "suffix": ""}],
                },
                {
                    "type": "table",
                    "headers": ["H"],
                    "rows": [["a"]],
                    "caption": None,
                    "column_widths": None,
                },
            ],
        )

    def test_document_builder_forwards_styles(self):
        text_style = TextStyle(font_size=11)
        paragraph_style = ParagraphStyle(alignment="START")
        caption_style = CaptionStyle(paragraph_style=paragraph_style)
        list_style = ListStyle(preset="BULLET_CHECKBOX")
        table_style = TableStyle(body_text_style=text_style)
        self.builder.add_heading(
            "H",
            text_style=text_style,
            paragraph_style=paragraph_style,
        )
        self.builder.add_paragraph(
            "P",
            text_style=text_style,
            paragraph_style=paragraph_style,
        )
        self.builder.add_hyperlink(
            "L",
            "https://x",
            text_style=text_style,
            paragraph_style=paragraph_style,
        )
        self.builder.add_linked_paragraph(
            ["L"],
            text_style=text_style,
            paragraph_style=paragraph_style,
        )
        self.builder.add_table_caption("T", "D", style=caption_style)
        self.builder.add_figure_caption("F", "D", style=caption_style)
        self.builder.add_bullet_list(["a"], style=list_style)
        self.builder.add_numbered_list(["a"], style=list_style)
        self.builder.add_link_list([["a"]], style=list_style)
        self.builder.add_table(["H"], [["a"]], style=table_style)
        self.builder.add_table(
            [],
            [["a", "b"]],
            header_rows=0,
            style=table_style,
            first_column_text_style=text_style,
            column_widths=[100, 200],
        )
        self.assertEqual(self.session.blocks[0]["text_style"], text_style)
        self.assertEqual(self.session.blocks[0]["paragraph_style"], paragraph_style)
        self.assertEqual(self.session.blocks[1]["text_style"], text_style)
        self.assertEqual(self.session.blocks[2]["paragraph_style"], paragraph_style)
        self.assertEqual(self.session.blocks[3]["text_style"], text_style)
        self.assertEqual(self.session.blocks[4]["style"], caption_style)
        self.assertEqual(self.session.blocks[5]["style"], caption_style)
        self.assertEqual(self.session.blocks[6]["style"], list_style)
        self.assertEqual(self.session.blocks[7]["style"], list_style)
        self.assertEqual(self.session.blocks[8]["style"], list_style)
        self.assertEqual(self.session.blocks[9]["style"], table_style)
        headerless = self.session.blocks[10]
        self.assertEqual(headerless["header_rows"], 0)
        self.assertEqual(headerless["headers"], [])
        self.assertEqual(headerless["style"], table_style)
        self.assertEqual(headerless["first_column_text_style"], text_style)
        self.assertEqual(headerless["column_widths"], [100, 200])

    def test_headerless_table_validation_and_widths(self):
        with self.assertRaisesRegex(GwscliError, "column_widths"):
            self.builder.add_table(
                [], [["a", "b"]], header_rows=0, column_widths=[100]
            )
        with self.assertRaisesRegex(GwscliError, "column_widths"):
            self.builder.add_table(
                [],
                [["a", "b"]],
                header_rows=0,
                column_widths=[100, 200, 300],
            )
        for bad in (
            [0, 100],
            [-1, 100],
            [True, 100],
            ["100", 100],
            [float("nan"), 100],
            [float("inf"), 100],
        ):
            with self.subTest(widths=bad):
                with self.assertRaisesRegex(GwscliError, "positive"):
                    self.builder.add_table(
                        [],
                        [["a", "b"]],
                        header_rows=0,
                        column_widths=bad,
                    )
        with self.assertRaisesRegex(GwscliError, "empty"):
            self.builder.add_table(
                ["H"], [["a", "b"]], header_rows=0
            )
        with self.assertRaisesRegex(GwscliError, "non-empty"):
            self.builder.add_table([], [], header_rows=0)
        with self.assertRaisesRegex(GwscliError, "header_rows"):
            self.builder.add_table(["H"], [["a"]], header_rows=2)


class DefaultRequestSnapshotTests(unittest.TestCase):
    def test_paragraph_default_and_legacy_flags(self):
        writer = ParagraphWriter()
        plain = {
            "type": "paragraph",
            "text": "Body",
            "bold": False,
            "italic": False,
            "alignment": "JUSTIFIED",
        }
        self.assertEqual(
            writer.compile_style(plain, 10, 20, {"tabId": "t1"}),
            [
                {
                    "updateParagraphStyle": {
                        "range": {
                            "startIndex": 10,
                            "endIndex": 19,
                            "tabId": "t1",
                        },
                        "paragraphStyle": {
                            "namedStyleType": "NORMAL_TEXT",
                            "alignment": "JUSTIFIED",
                        },
                        "fields": "namedStyleType,alignment",
                    }
                }
            ],
        )
        emphasized = dict(plain, bold=True, italic=True)
        self.assertEqual(
            writer.compile_style(emphasized, 10, 20, {"tabId": "t1"}),
            [
                {
                    "updateParagraphStyle": {
                        "range": {
                            "startIndex": 10,
                            "endIndex": 19,
                            "tabId": "t1",
                        },
                        "paragraphStyle": {
                            "namedStyleType": "NORMAL_TEXT",
                            "alignment": "JUSTIFIED",
                        },
                        "fields": "namedStyleType,alignment",
                    }
                },
                {
                    "updateTextStyle": {
                        "range": {
                            "startIndex": 10,
                            "endIndex": 19,
                            "tabId": "t1",
                        },
                        "textStyle": {"bold": True, "italic": True},
                        "fields": "bold,italic",
                    }
                },
            ],
        )

    def test_caption_defaults(self):
        writer = ParagraphWriter()
        block = {
            "type": "table_caption",
            "label": "Table 1.",
            "description": "Description",
        }
        full = "Table 1. - Description"
        start = 5
        end = start + len(full) + 1
        text_end = end - 1
        label_end = start + len("Table 1.")
        self.assertEqual(
            writer.compile_style(block, start, end, {}),
            [
                {
                    "updateParagraphStyle": {
                        "range": {
                            "startIndex": start,
                            "endIndex": text_end,
                        },
                        "paragraphStyle": {
                            "namedStyleType": "NORMAL_TEXT",
                            "alignment": "START",
                            "indentStart": {"magnitude": 0, "unit": "PT"},
                            "indentFirstLine": {"magnitude": 0, "unit": "PT"},
                        },
                        "fields": (
                            "namedStyleType,alignment,indentStart,"
                            "indentFirstLine"
                        ),
                    }
                },
                {
                    "updateTextStyle": {
                        "range": {
                            "startIndex": start,
                            "endIndex": label_end,
                        },
                        "textStyle": {"bold": True, "italic": True},
                        "fields": "bold,italic",
                    }
                },
                {
                    "updateTextStyle": {
                        "range": {
                            "startIndex": label_end,
                            "endIndex": text_end,
                        },
                        "textStyle": {"italic": True},
                        "fields": "italic",
                    }
                },
            ],
        )
        figure = dict(block, type="figure_caption")
        self.assertEqual(
            writer.compile_style(figure, start, end, {})[0][
                "updateParagraphStyle"
            ]["paragraphStyle"]["alignment"],
            "CENTER",
        )

    def test_list_defaults_and_order(self):
        writer = ListWriter()
        block = {
            "type": "bullet_list",
            "items": [{"text": "a", "suffix": ""}, {"text": "b", "suffix": ""}],
        }
        self.assertEqual(
            writer.compile_styles(block, [(10, 12), (12, 14)], {"tabId": "t1"}),
            [
                {
                    "updateParagraphStyle": {
                        "range": {
                            "startIndex": 10,
                            "endIndex": 11,
                            "tabId": "t1",
                        },
                        "paragraphStyle": {"namedStyleType": "NORMAL_TEXT"},
                        "fields": "namedStyleType",
                    }
                },
                {
                    "createParagraphBullets": {
                        "range": {
                            "startIndex": 10,
                            "endIndex": 11,
                            "tabId": "t1",
                        },
                        "bulletPreset": BULLET_PRESET,
                    }
                },
                {
                    "updateParagraphStyle": {
                        "range": {
                            "startIndex": 12,
                            "endIndex": 13,
                            "tabId": "t1",
                        },
                        "paragraphStyle": {"namedStyleType": "NORMAL_TEXT"},
                        "fields": "namedStyleType",
                    }
                },
                {
                    "createParagraphBullets": {
                        "range": {
                            "startIndex": 12,
                            "endIndex": 13,
                            "tabId": "t1",
                        },
                        "bulletPreset": BULLET_PRESET,
                    }
                },
            ],
        )
        numbered = dict(block, type="numbered_list")
        requests = writer.compile_styles(numbered, [(10, 12)], {})
        self.assertEqual(
            requests[1]["createParagraphBullets"]["bulletPreset"],
            NUMBERED_PRESET,
        )

    def test_data_table_default_requests(self):
        table = _table_element(1, [["", ""], ["", ""]])
        table_fill, table_styles = _compile_table(_table_block(), table)
        self.assertEqual(
            table_fill,
            [
                {
                    "insertText": {
                        "location": {"index": 1},
                        "text": "H1",
                    }
                },
                {
                    "insertText": {
                        "location": {"index": 2},
                        "text": "H2",
                    }
                },
                {
                    "insertText": {
                        "location": {"index": 3},
                        "text": "a",
                    }
                },
                {
                    "insertText": {
                        "location": {"index": 4},
                        "text": "b",
                    }
                },
            ],
        )
        expected = [
            {
                "updateTextStyle": {
                    "range": {"startIndex": 1, "endIndex": 3},
                    "textStyle": {"bold": True},
                    "fields": "bold",
                }
            },
            {
                "updateTextStyle": {
                    "range": {"startIndex": 2, "endIndex": 4},
                    "textStyle": {"bold": True},
                    "fields": "bold",
                }
            },
            {
                "updateTableCellStyle": {
                    "tableRange": _cell_ref(1, 0, 0),
                    "tableCellStyle": {
                        "borderTop": _opaque_border(0.5),
                        "borderBottom": _opaque_border(0.5),
                        "borderLeft": _opaque_border(0.5),
                        "borderRight": _opaque_border(0.5),
                        "backgroundColor": {
                            "color": {"rgbColor": dict(HEADER_FILL)}
                        },
                    },
                    "fields": (
                        "borderTop,borderBottom,borderLeft,"
                        "borderRight,backgroundColor"
                    ),
                }
            },
            {
                "updateParagraphStyle": {
                    "range": {"startIndex": 1, "endIndex": 1},
                    "paragraphStyle": {
                        "alignment": "START",
                        "indentStart": {"magnitude": 0, "unit": "PT"},
                        "indentFirstLine": {"magnitude": 0, "unit": "PT"},
                        "spaceAbove": {"magnitude": 0, "unit": "PT"},
                        "spaceBelow": {"magnitude": 0, "unit": "PT"},
                    },
                    "fields": (
                        "alignment,indentStart,indentFirstLine,"
                        "spaceAbove,spaceBelow"
                    ),
                }
            },
            {
                "updateTableCellStyle": {
                    "tableRange": _cell_ref(1, 0, 1),
                    "tableCellStyle": {
                        "borderTop": _opaque_border(0.5),
                        "borderBottom": _opaque_border(0.5),
                        "borderLeft": _opaque_border(0.5),
                        "borderRight": _opaque_border(0.5),
                        "backgroundColor": {
                            "color": {"rgbColor": dict(HEADER_FILL)}
                        },
                    },
                    "fields": (
                        "borderTop,borderBottom,borderLeft,"
                        "borderRight,backgroundColor"
                    ),
                }
            },
            {
                "updateParagraphStyle": {
                    "range": {"startIndex": 2, "endIndex": 2},
                    "paragraphStyle": {
                        "alignment": "START",
                        "indentStart": {"magnitude": 0, "unit": "PT"},
                        "indentFirstLine": {"magnitude": 0, "unit": "PT"},
                        "spaceAbove": {"magnitude": 0, "unit": "PT"},
                        "spaceBelow": {"magnitude": 0, "unit": "PT"},
                    },
                    "fields": (
                        "alignment,indentStart,indentFirstLine,"
                        "spaceAbove,spaceBelow"
                    ),
                }
            },
            {
                "updateTableCellStyle": {
                    "tableRange": _cell_ref(1, 1, 0),
                    "tableCellStyle": {
                        "borderTop": _opaque_border(0.5),
                        "borderBottom": _opaque_border(0.5),
                        "borderLeft": _opaque_border(0.5),
                        "borderRight": _opaque_border(0.5),
                    },
                    "fields": "borderTop,borderBottom,borderLeft,borderRight",
                }
            },
            {
                "updateParagraphStyle": {
                    "range": {"startIndex": 3, "endIndex": 3},
                    "paragraphStyle": {
                        "alignment": "START",
                        "indentStart": {"magnitude": 0, "unit": "PT"},
                        "indentFirstLine": {"magnitude": 0, "unit": "PT"},
                        "spaceAbove": {"magnitude": 0, "unit": "PT"},
                        "spaceBelow": {"magnitude": 0, "unit": "PT"},
                    },
                    "fields": (
                        "alignment,indentStart,indentFirstLine,"
                        "spaceAbove,spaceBelow"
                    ),
                }
            },
            {
                "updateTableCellStyle": {
                    "tableRange": _cell_ref(1, 1, 1),
                    "tableCellStyle": {
                        "borderTop": _opaque_border(0.5),
                        "borderBottom": _opaque_border(0.5),
                        "borderLeft": _opaque_border(0.5),
                        "borderRight": _opaque_border(0.5),
                    },
                    "fields": "borderTop,borderBottom,borderLeft,borderRight",
                }
            },
            {
                "updateParagraphStyle": {
                    "range": {"startIndex": 4, "endIndex": 4},
                    "paragraphStyle": {
                        "alignment": "START",
                        "indentStart": {"magnitude": 0, "unit": "PT"},
                        "indentFirstLine": {"magnitude": 0, "unit": "PT"},
                        "spaceAbove": {"magnitude": 0, "unit": "PT"},
                        "spaceBelow": {"magnitude": 0, "unit": "PT"},
                    },
                    "fields": (
                        "alignment,indentStart,indentFirstLine,"
                        "spaceAbove,spaceBelow"
                    ),
                }
            },
            {
                "updateTableColumnProperties": {
                    "tableStartLocation": {"index": 1},
                    "columnIndices": [0],
                    "tableColumnProperties": {
                        "width": {"magnitude": 200.0, "unit": "PT"},
                        "widthType": "FIXED_WIDTH",
                    },
                    "fields": "width,widthType",
                }
            },
            {
                "updateTableColumnProperties": {
                    "tableStartLocation": {"index": 1},
                    "columnIndices": [1],
                    "tableColumnProperties": {
                        "width": {"magnitude": 200.0, "unit": "PT"},
                        "widthType": "FIXED_WIDTH",
                    },
                    "fields": "width,widthType",
                }
            },
            {
                "pinTableHeaderRows": {
                    "tableStartLocation": {"index": 1},
                    "pinnedHeaderRowsCount": 1,
                }
            },
        ]
        self.assertEqual(table_styles, expected)

    def test_headerless_table_default_requests(self):
        table = _table_element(1, [["", ""]])
        block = _table_block(
            headers=[],
            rows=[["CPU", "Central unit"]],
            header_rows=0,
        )
        table_fill, table_styles = _compile_table(
            block, table, usable_width_pt=451.28
        )
        self.assertEqual(
            table_fill,
            [
                {
                    "insertText": {
                        "location": {"index": 1},
                        "text": "CPU",
                    }
                },
                {
                    "insertText": {
                        "location": {"index": 2},
                        "text": "Central unit",
                    }
                },
            ],
        )
        self.assertFalse(
            any("updateTextStyle" in request for request in table_styles)
        )
        self.assertFalse(
            any("pinTableHeaderRows" in request for request in table_styles)
        )
        self.assertFalse(
            any("updateTableRowStyle" in request for request in table_styles)
        )
        cell_styles = [
            request["updateTableCellStyle"]["tableCellStyle"]
            for request in table_styles
            if "updateTableCellStyle" in request
        ]
        self.assertEqual(len(cell_styles), 2)
        for cell_style in cell_styles:
            self.assertNotIn("backgroundColor", cell_style)
            self.assertEqual(
                cell_style["borderTop"]["width"],
                {"magnitude": 0.5, "unit": "PT"},
            )
        width_requests = [
            request["updateTableColumnProperties"]
            for request in table_styles
            if "updateTableColumnProperties" in request
        ]
        self.assertEqual(
            [
                request["tableColumnProperties"]["width"]["magnitude"]
                for request in width_requests
            ],
            [225.64, 225.64],
        )
        paragraph_requests = [
            request["updateParagraphStyle"]["paragraphStyle"]
            for request in table_styles
            if "updateParagraphStyle" in request
        ]
        self.assertTrue(
            all(
                style["spaceAbove"] == {"magnitude": 0, "unit": "PT"}
                and style["spaceBelow"] == {"magnitude": 0, "unit": "PT"}
                for style in paragraph_requests
            )
        )

    def test_mixed_default_request_order(self):
        session, _ = open_session()
        elements, title, heading, _old = base_elements()
        session.blocks = [
            {"type": "heading", "text": "1 A", "level": 1},
            {
                "type": "paragraph",
                "text": "Body",
                "bold": False,
                "italic": False,
                "alignment": "JUSTIFIED",
            },
            {"type": "table_caption", "label": "Table 1.", "description": "D"},
            {
                "type": "bullet_list",
                "items": [{"text": "item", "suffix": ""}],
            },
            {"type": "table", "headers": ["H1", "H2"], "rows": [["a", "b"]]},
        ]
        h = _paragraph("1 A", start=heading["startIndex"], style="HEADING_1")
        p = _paragraph("Body", start=h["endIndex"])
        c = _paragraph("Table 1. - D", start=p["endIndex"])
        li = _paragraph("item", start=c["endIndex"])
        li["paragraph"]["bullet"] = {"listId": "kix.x", "nestingLevel": 0}
        t = _table_element(li["endIndex"], [["", ""], ["", ""]])
        tail = {
            "startIndex": t["endIndex"],
            "endIndex": t["endIndex"] + 1,
            "sectionBreak": {},
        }
        styles, fills = session.renderer.compile_formatting(
            [title, h, p, c, li, t, tail], 1
        )
        keys = [next(iter(request)) for request in styles]
        self.assertEqual(
            keys,
            [
                "deleteParagraphBullets",
                "updateParagraphStyle",
                "updateParagraphStyle",
                "updateParagraphStyle",
                "updateTextStyle",
                "updateTextStyle",
                "updateParagraphStyle",
                "createParagraphBullets",
                "updateTextStyle",
                "updateTextStyle",
                "updateTableCellStyle",
                "updateParagraphStyle",
                "updateTableCellStyle",
                "updateParagraphStyle",
                "updateTableCellStyle",
                "updateParagraphStyle",
                "updateTableCellStyle",
                "updateParagraphStyle",
                "updateTableColumnProperties",
                "updateTableColumnProperties",
                "pinTableHeaderRows",
            ],
        )
        self.assertTrue(fills)


class ParagraphFormattingTests(unittest.TestCase):
    def _paragraph_block(self, **overrides):
        block = {
            "type": "paragraph",
            "text": "Body",
            "bold": False,
            "italic": False,
            "alignment": "JUSTIFIED",
        }
        block.update(overrides)
        return block

    def test_font_fields_ordering_and_no_synthetic_weight(self):
        block = self._paragraph_block(
            text_style=TextStyle(
                font_family="Arial",
                font_size=11,
                underline=True,
                strikethrough=True,
                foreground_color=(0.1, 0.2, 0.3),
                background_color=(0.9, 0.8, 0.7),
            )
        )
        requests = ParagraphWriter().compile_style(block, 1, 6, {})
        text_request = requests[1]["updateTextStyle"]
        self.assertEqual(
            text_request["textStyle"],
            {
                "underline": True,
                "strikethrough": True,
                "fontSize": {"magnitude": 11, "unit": "PT"},
                "weightedFontFamily": {"fontFamily": "Arial"},
                "foregroundColor": {
                    "color": {
                        "rgbColor": {"red": 0.1, "green": 0.2, "blue": 0.3}
                    }
                },
                "backgroundColor": {
                    "color": {
                        "rgbColor": {"red": 0.9, "green": 0.8, "blue": 0.7}
                    }
                },
            },
        )
        self.assertEqual(
            text_request["fields"],
            (
                "underline,strikethrough,fontSize,weightedFontFamily,"
                "foregroundColor,backgroundColor"
            ),
        )
        self.assertNotIn(
            "weight", text_request["textStyle"]["weightedFontFamily"]
        )

    def test_explicit_weight_and_bold_both_emitted(self):
        block = self._paragraph_block(
            text_style=TextStyle(
                font_family="Arial",
                font_weight=700,
                bold=True,
            )
        )
        text_request = ParagraphWriter().compile_style(block, 1, 6, {})[1][
            "updateTextStyle"
        ]
        self.assertEqual(
            text_request["textStyle"],
            {
                "bold": True,
                "weightedFontFamily": {
                    "fontFamily": "Arial",
                    "weight": 700,
                },
            },
        )
        self.assertEqual(text_request["fields"], "bold,weightedFontFamily")

    def test_legacy_merge_and_explicit_false(self):
        block = self._paragraph_block(
            bold=True,
            italic=True,
            text_style=TextStyle(bold=False, italic=False, font_size=12),
        )
        text_request = ParagraphWriter().compile_style(block, 1, 6, {})[1][
            "updateTextStyle"
        ]
        self.assertEqual(
            text_request["textStyle"],
            {
                "bold": False,
                "italic": False,
                "fontSize": {"magnitude": 12, "unit": "PT"},
            },
        )
        self.assertEqual(text_request["fields"], "bold,italic,fontSize")

    def test_explicit_style_false_without_legacy_emits_field(self):
        block = self._paragraph_block(
            text_style=TextStyle(italic=False)
        )
        requests = ParagraphWriter().compile_style(block, 1, 6, {})
        self.assertEqual(len(requests), 2)
        self.assertEqual(
            requests[1]["updateTextStyle"]["textStyle"], {"italic": False}
        )

    def test_paragraph_style_override_and_field_order(self):
        block = self._paragraph_block(
            alignment="CENTER",
            paragraph_style=ParagraphStyle(
                alignment="START",
                indent_start=36,
                indent_first_line=18,
                indent_end=-2,
                space_above=10,
                space_below=4,
                line_spacing=115,
            ),
        )
        request = ParagraphWriter().compile_style(block, 1, 6, {})[0][
            "updateParagraphStyle"
        ]
        self.assertEqual(
            request["paragraphStyle"],
            {
                "namedStyleType": "NORMAL_TEXT",
                "alignment": "START",
                "indentStart": {"magnitude": 36, "unit": "PT"},
                "indentFirstLine": {"magnitude": 18, "unit": "PT"},
                "indentEnd": {"magnitude": -2, "unit": "PT"},
                "spaceAbove": {"magnitude": 10, "unit": "PT"},
                "spaceBelow": {"magnitude": 4, "unit": "PT"},
                "lineSpacing": 115,
            },
        )
        self.assertEqual(
            request["fields"],
            (
                "namedStyleType,alignment,indentStart,indentFirstLine,"
                "indentEnd,spaceAbove,spaceBelow,lineSpacing"
            ),
        )

    def test_heading_styles(self):
        block = {
            "type": "heading",
            "text": "1 Intro",
            "level": 2,
            "text_style": TextStyle(font_size=14, font_weight=600, font_family="Arial"),
            "paragraph_style": ParagraphStyle(alignment="CENTER", space_above=12),
        }
        requests = ParagraphWriter().compile_style(block, 1, 8, {})
        self.assertEqual(
            requests[0]["updateParagraphStyle"]["paragraphStyle"],
            {
                "namedStyleType": "HEADING_2",
                "alignment": "CENTER",
                "spaceAbove": {"magnitude": 12, "unit": "PT"},
            },
        )
        self.assertEqual(
            requests[0]["updateParagraphStyle"]["fields"],
            "namedStyleType,alignment,spaceAbove",
        )
        self.assertEqual(
            requests[1]["updateTextStyle"]["textStyle"],
            {
                "fontSize": {"magnitude": 14, "unit": "PT"},
                "weightedFontFamily": {"fontFamily": "Arial", "weight": 600},
            },
        )

    def test_caption_italic_removal_and_alignment(self):
        block = {
            "type": "table_caption",
            "label": "Table 1.",
            "description": "Description",
            "style": CaptionStyle(
                label_text_style=TextStyle(italic=False),
                description_text_style=TextStyle(italic=False),
                paragraph_style=ParagraphStyle(
                    alignment="END", indent_start=12
                ),
            ),
        }
        full = "Table 1. - Description"
        start = 5
        end = start + len(full) + 1
        text_end = end - 1
        label_end = start + len("Table 1.")
        requests = ParagraphWriter().compile_style(block, start, end, {})
        self.assertEqual(
            requests[0]["updateParagraphStyle"]["paragraphStyle"],
            {
                "namedStyleType": "NORMAL_TEXT",
                "alignment": "END",
                "indentStart": {"magnitude": 12, "unit": "PT"},
                "indentFirstLine": {"magnitude": 0, "unit": "PT"},
            },
        )
        self.assertEqual(
            requests[1]["updateTextStyle"]["textStyle"],
            {"bold": True, "italic": False},
        )
        self.assertEqual(
            requests[1]["updateTextStyle"]["range"],
            {"startIndex": start, "endIndex": label_end},
        )
        self.assertEqual(
            requests[2]["updateTextStyle"]["textStyle"],
            {"italic": False},
        )
        self.assertEqual(
            requests[2]["updateTextStyle"]["range"],
            {"startIndex": label_end, "endIndex": text_end},
        )

    def test_caption_utf16_ranges(self):
        block = {
            "type": "table_caption",
            "label": "😀",
            "description": "x",
        }
        start = 5
        full = "😀 - x"
        end = start + len(full.encode("utf-16-le")) // 2 + 1
        requests = ParagraphWriter().compile_style(block, start, end, {})
        self.assertEqual(
            requests[1]["updateTextStyle"]["range"],
            {"startIndex": 5, "endIndex": 7},
        )
        self.assertEqual(
            requests[2]["updateTextStyle"]["range"],
            {"startIndex": 7, "endIndex": 11},
        )

    def test_hyperlink_base_text_style_precedes_link(self):
        block = {
            "type": "hyperlink_paragraph",
            "runs": [
                {"text": "See ", "url": None},
                {"text": "guide", "url": "https://g"},
            ],
            "alignment": "START",
            "text_style": TextStyle(font_size=10),
            "paragraph_style": ParagraphStyle(alignment="JUSTIFIED"),
        }
        requests = ParagraphWriter().compile_style(block, 10, 20, {})
        self.assertEqual(
            [next(iter(request)) for request in requests],
            ["updateParagraphStyle", "updateTextStyle", "updateTextStyle"],
        )
        self.assertEqual(
            requests[1]["updateTextStyle"]["textStyle"],
            {"fontSize": {"magnitude": 10, "unit": "PT"}},
        )
        self.assertEqual(
            requests[1]["updateTextStyle"]["fields"], "fontSize"
        )
        self.assertEqual(
            requests[2]["updateTextStyle"]["textStyle"],
            {"link": {"url": "https://g"}},
        )
        self.assertEqual(
            requests[2]["updateTextStyle"]["range"],
            {"startIndex": 14, "endIndex": 19},
        )


class ListFormattingTests(unittest.TestCase):
    def test_preset_override_and_default_order_retained(self):
        writer = ListWriter()
        block = {
            "type": "bullet_list",
            "items": [{"text": "a", "suffix": ""}, {"text": "b", "suffix": ""}],
            "style": ListStyle(preset="BULLET_CHECKBOX"),
        }
        requests = writer.compile_styles(
            block, [(10, 12), (12, 14)], {"tabId": "t1"}
        )
        self.assertEqual(
            [next(iter(request)) for request in requests],
            [
                "updateParagraphStyle",
                "createParagraphBullets",
                "updateParagraphStyle",
                "createParagraphBullets",
            ],
        )
        self.assertTrue(
            all(
                request["createParagraphBullets"]["bulletPreset"]
                == "BULLET_CHECKBOX"
                for request in requests
                if "createParagraphBullets" in request
            )
        )

    def test_styled_paragraph_overrides_after_bullets(self):
        writer = ListWriter()
        block = {
            "type": "bullet_list",
            "items": [{"text": "a", "suffix": ""}, {"text": "b", "suffix": ""}],
            "style": ListStyle(
                paragraph_style=ParagraphStyle(
                    alignment="START", indent_start=18
                ),
                text_style=TextStyle(font_size=10),
            ),
        }
        requests = writer.compile_styles(block, [(10, 12), (12, 14)], {})
        self.assertEqual(
            [next(iter(request)) for request in requests],
            [
                "updateParagraphStyle",
                "createParagraphBullets",
                "updateParagraphStyle",
                "createParagraphBullets",
                "updateParagraphStyle",
                "updateParagraphStyle",
                "updateTextStyle",
                "updateTextStyle",
            ],
        )
        styled = requests[4]["updateParagraphStyle"]
        self.assertEqual(
            styled["paragraphStyle"],
            {
                "alignment": "START",
                "indentStart": {"magnitude": 18, "unit": "PT"},
            },
        )
        self.assertEqual(styled["fields"], "alignment,indentStart")
        self.assertEqual(
            requests[4]["updateParagraphStyle"]["range"],
            {"startIndex": 10, "endIndex": 11},
        )
        text_requests = [
            request["updateTextStyle"]
            for request in requests
            if "updateTextStyle" in request
        ]
        self.assertEqual(
            [request["range"] for request in text_requests],
            [
                {"startIndex": 10, "endIndex": 11},
                {"startIndex": 12, "endIndex": 13},
            ],
        )
        self.assertEqual(
            text_requests[0]["textStyle"],
            {"fontSize": {"magnitude": 10, "unit": "PT"}},
        )

    def test_hyperlink_list_text_style_before_links(self):
        writer = ListWriter()
        block = {
            "type": "hyperlink_list",
            "ordered": True,
            "items": [
                {
                    "runs": [
                        {"text": "Ref ", "url": None},
                        {"text": "Hub", "url": "https://h"},
                    ]
                }
            ],
            "style": ListStyle(text_style=TextStyle(underline=True)),
        }
        requests = writer.compile_styles(block, [(30, 37)], {})
        self.assertEqual(
            [next(iter(request)) for request in requests],
            [
                "updateParagraphStyle",
                "createParagraphBullets",
                "updateTextStyle",
                "updateTextStyle",
            ],
        )
        self.assertEqual(
            requests[2]["updateTextStyle"]["textStyle"],
            {"underline": True},
        )
        self.assertEqual(
            requests[2]["updateTextStyle"]["fields"], "underline"
        )
        self.assertEqual(
            requests[3]["updateTextStyle"]["textStyle"],
            {"link": {"url": "https://h"}},
        )


class TableFormattingTests(unittest.TestCase):
    def _table_style_requests(self, block, table=None):
        _fill, styles = _compile_table(block, table)
        return styles

    def test_header_and_body_text_style_merge(self):
        block = _table_block(
            style=TableStyle(
                header_text_style=TextStyle(font_family="Arial"),
                body_text_style=TextStyle(font_size=9),
            )
        )
        styles = self._table_style_requests(block)
        text_requests = [
            request["updateTextStyle"]
            for request in styles
            if "updateTextStyle" in request
        ]
        self.assertEqual(
            text_requests[0]["textStyle"],
            {
                "bold": True,
                "weightedFontFamily": {"fontFamily": "Arial"},
            },
        )
        self.assertEqual(
            text_requests[0]["fields"], "bold,weightedFontFamily"
        )
        self.assertNotIn("weight", text_requests[0]["textStyle"]["weightedFontFamily"])
        self.assertEqual(
            text_requests[2]["textStyle"],
            {"fontSize": {"magnitude": 9, "unit": "PT"}},
        )
        self.assertEqual(text_requests[2]["fields"], "fontSize")

    def test_header_bold_clear_and_body_bold_clear(self):
        block = _table_block(
            style=TableStyle(
                header_text_style=TextStyle(bold=False),
                body_text_style=TextStyle(bold=False),
            )
        )
        styles = self._table_style_requests(block)
        text_requests = [
            request["updateTextStyle"]
            for request in styles
            if "updateTextStyle" in request
        ]
        self.assertEqual(len(text_requests), 4)
        self.assertTrue(
            all(request["textStyle"] == {"bold": False} for request in text_requests)
        )

    def test_header_cell_style_and_body_cell_style(self):
        block = _table_block(
            style=TableStyle(
                header_cell_style=TableCellStyle(
                    background_color=(0.1, 0.2, 0.3)
                ),
                body_cell_style=TableCellStyle(
                    background_color=(1.0, 0.0, 0.0),
                    border=BorderStyle(
                        width=0.25,
                        color=(0.0, 0.0, 1.0),
                        dash_style="DASH",
                    ),
                    border_top=BorderStyle(width=0),
                    padding_top=4,
                    padding_bottom=5,
                    padding_left=6,
                    padding_right=7,
                    content_alignment="MIDDLE",
                ),
            )
        )
        styles = self._table_style_requests(block)
        cell_requests = [
            request["updateTableCellStyle"]
            for request in styles
            if "updateTableCellStyle" in request
        ]
        header = cell_requests[0]
        self.assertEqual(
            header["tableCellStyle"]["backgroundColor"],
            {"color": {"rgbColor": {"red": 0.1, "green": 0.2, "blue": 0.3}}},
        )
        self.assertEqual(
            header["fields"],
            "borderTop,borderBottom,borderLeft,borderRight,backgroundColor",
        )
        body = cell_requests[2]
        self.assertEqual(
            body["fields"],
            (
                "borderTop,borderBottom,borderLeft,borderRight,"
                "backgroundColor,paddingTop,paddingBottom,paddingLeft,"
                "paddingRight,contentAlignment"
            ),
        )
        self.assertEqual(
            body["tableCellStyle"]["backgroundColor"],
            {"color": {"rgbColor": {"red": 1.0, "green": 0.0, "blue": 0.0}}},
        )
        self.assertEqual(
            body["tableCellStyle"]["borderTop"]["width"],
            {"magnitude": 0, "unit": "PT"},
        )
        self.assertEqual(
            body["tableCellStyle"]["borderBottom"],
            border_json(
                BorderStyle(
                    width=0.25,
                    color=(0.0, 0.0, 1.0),
                    dash_style="DASH",
                )
            ),
        )
        self.assertEqual(
            body["tableCellStyle"]["paddingTop"],
            {"magnitude": 4, "unit": "PT"},
        )
        self.assertEqual(body["tableCellStyle"]["contentAlignment"], "MIDDLE")

    def test_paragraph_style_overrides_and_order(self):
        block = _table_block(
            style=TableStyle(
                header_paragraph_style=ParagraphStyle(
                    alignment="CENTER", space_above=2, line_spacing=120
                ),
                body_paragraph_style=ParagraphStyle(
                    indent_end=5, indent_first_line=-10
                ),
            )
        )
        styles = self._table_style_requests(block)
        paragraph_requests = [
            request["updateParagraphStyle"]
            for request in styles
            if "updateParagraphStyle" in request
        ]
        header = paragraph_requests[0]
        self.assertEqual(
            header["paragraphStyle"],
            {
                "alignment": "CENTER",
                "indentStart": {"magnitude": 0, "unit": "PT"},
                "indentFirstLine": {"magnitude": 0, "unit": "PT"},
                "spaceAbove": {"magnitude": 2, "unit": "PT"},
                "spaceBelow": {"magnitude": 0, "unit": "PT"},
                "lineSpacing": 120,
            },
        )
        self.assertEqual(
            header["fields"],
            (
                "alignment,indentStart,indentFirstLine,spaceAbove,"
                "spaceBelow,lineSpacing"
            ),
        )
        body = paragraph_requests[2]
        self.assertEqual(
            body["paragraphStyle"]["indentFirstLine"],
            {"magnitude": -10, "unit": "PT"},
        )
        self.assertEqual(
            body["paragraphStyle"]["indentEnd"],
            {"magnitude": 5, "unit": "PT"},
        )
        self.assertEqual(
            body["fields"],
            (
                "alignment,indentStart,indentFirstLine,indentEnd,"
                "spaceAbove,spaceBelow"
            ),
        )

    def test_row_style_shape_and_placement(self):
        block = _table_block(
            style=TableStyle(header_row_min_height=34.5)
        )
        styles = self._table_style_requests(block)
        row_requests = [
            (index, request)
            for index, request in enumerate(styles)
            if "updateTableRowStyle" in request
        ]
        self.assertEqual(len(row_requests), 1)
        index, request = row_requests[0]
        self.assertEqual(
            request,
            {
                "updateTableRowStyle": {
                    "tableStartLocation": {"index": 1},
                    "rowIndices": [0],
                    "tableRowStyle": {
                        "minRowHeight": {
                            "magnitude": 34.5,
                            "unit": "PT",
                        }
                    },
                    "fields": "minRowHeight",
                }
            },
        )
        paragraph_indices = [
            i for i, item in enumerate(styles) if "updateParagraphStyle" in item
        ]
        width_indices = [
            i
            for i, item in enumerate(styles)
            if "updateTableColumnProperties" in item
        ]
        self.assertGreater(index, max(paragraph_indices))
        self.assertLess(index, min(width_indices))

    def test_pin_header_row_tristate(self):
        for pin, expected in ((None, True), (True, True), (False, False)):
            with self.subTest(pin=pin):
                block = _table_block(style=TableStyle(pin_header_row=pin))
                styles = self._table_style_requests(block)
                self.assertEqual(
                    any("pinTableHeaderRows" in request for request in styles),
                    expected,
                )

    def test_headerless_table_styles_precedence_and_widths(self):
        block = _table_block(
            headers=[],
            rows=[["CPU", "Central unit"]],
            header_rows=0,
            style=TableStyle(
                header_text_style=TextStyle(font_family="Ignored"),
                header_paragraph_style=ParagraphStyle(alignment="END"),
                header_cell_style=TableCellStyle(padding_top=99),
                header_row_min_height=50,
                pin_header_row=False,
                body_text_style=TextStyle(font_size=10, bold=False),
                body_paragraph_style=ParagraphStyle(alignment="CENTER"),
                body_cell_style=TableCellStyle(
                    border=BorderStyle(width=0.25),
                    padding_left=3,
                ),
            ),
            first_column_text_style=TextStyle(bold=True),
            column_widths=[100, 200],
        )
        table = _table_element(1, [["", ""]])
        _fill, styles = _compile_table(block, table)
        self.assertFalse(
            any("updateTableRowStyle" in request for request in styles)
        )
        self.assertFalse(
            any("pinTableHeaderRows" in request for request in styles)
        )
        text_requests = [
            request["updateTextStyle"]
            for request in styles
            if "updateTextStyle" in request
        ]
        self.assertEqual(len(text_requests), 2)
        self.assertEqual(
            text_requests[0]["textStyle"],
            {
                "bold": True,
                "fontSize": {"magnitude": 10, "unit": "PT"},
            },
        )
        self.assertEqual(text_requests[0]["fields"], "bold,fontSize")
        self.assertEqual(
            text_requests[1]["textStyle"],
            {
                "bold": False,
                "fontSize": {"magnitude": 10, "unit": "PT"},
            },
        )
        self.assertEqual(text_requests[1]["fields"], "bold,fontSize")
        cell_requests = [
            request["updateTableCellStyle"]
            for request in styles
            if "updateTableCellStyle" in request
        ]
        self.assertEqual(
            cell_requests[0]["tableCellStyle"]["borderTop"]["width"],
            {"magnitude": 0.25, "unit": "PT"},
        )
        self.assertEqual(
            cell_requests[0]["tableCellStyle"]["paddingLeft"],
            {"magnitude": 3, "unit": "PT"},
        )
        self.assertNotIn("paddingTop", cell_requests[0]["tableCellStyle"])
        paragraph_requests = [
            request["updateParagraphStyle"]
            for request in styles
            if "updateParagraphStyle" in request
        ]
        self.assertTrue(
            all(
                request["paragraphStyle"]["alignment"] == "CENTER"
                for request in paragraph_requests
            )
        )
        width_requests = [
            request["updateTableColumnProperties"]
            for request in styles
            if "updateTableColumnProperties" in request
        ]
        self.assertEqual(
            [request["columnIndices"] for request in width_requests],
            [[0], [1]],
        )
        self.assertEqual(
            [
                request["tableColumnProperties"]["width"]["magnitude"]
                for request in width_requests
            ],
            [100.0, 200.0],
        )
        default_block = _table_block(
            headers=[],
            rows=[["CPU", "Central unit"]],
            header_rows=0,
        )
        _default_fill, default_styles = _compile_table(default_block, table)
        default_widths = [
            request["tableColumnProperties"]["width"]["magnitude"]
            for request in default_styles
            if "updateTableColumnProperties" in request
        ]
        self.assertEqual(default_widths, [200.0, 200.0])
        self.assertFalse(
            any("pinTableHeaderRows" in request for request in default_styles)
        )

    def test_empty_cells_do_not_emit_text_styles(self):
        block = _table_block(
            headers=["", "H2"],
            rows=[["", "b"]],
            style=TableStyle(
                header_text_style=TextStyle(font_size=11),
                body_text_style=TextStyle(font_size=10),
            ),
        )
        table = _table_element(1, [["", ""], ["", ""]])
        styles = self._table_style_requests(block, table)
        text_requests = [
            request["updateTextStyle"]
            for request in styles
            if "updateTextStyle" in request
        ]
        self.assertEqual(len(text_requests), 2)
        self.assertTrue(
            all(
                request["range"]["startIndex"] < request["range"]["endIndex"]
                for request in text_requests
            )
        )


class VerifierAlignmentTests(unittest.TestCase):
    def _verify_with(self, session, generated):
        elements, title, heading, _old = base_elements()
        tail = {
            "startIndex": generated[-1]["endIndex"] if generated else 1,
            "endIndex": (generated[-1]["endIndex"] if generated else 1) + 1,
            "sectionBreak": {},
        }
        final_elements = [title, *generated, tail]
        with patch(
            "gwscli_wrapper.writing_docs._fetch_resource",
            return_value=payload_with(final_elements, "r2"),
        ):
            return session.verify()

    def _body_payload(self, alignment=None, *, text="Body"):
        elements, title, heading, _old = base_elements()
        head = _paragraph("1 New", start=heading["startIndex"], style="HEADING_1")
        body = _paragraph(text, start=head["endIndex"])
        if alignment is not None:
            body["paragraph"]["paragraphStyle"]["alignment"] = alignment
        return [head, body]

    def test_explicit_paragraph_alignment_match_and_mismatch(self):
        session, _ = open_session()
        session.builder.add_heading("1 New", level=1)
        session.builder.add_paragraph(
            "Body",
            paragraph_style=ParagraphStyle(alignment="START"),
        )
        checks = self._verify_with(session, self._body_payload("START"))
        self.assertTrue(checks["alignment_ok"])
        checks = self._verify_with(session, self._body_payload("CENTER"))
        self.assertFalse(checks["alignment_ok"])

    def test_legacy_paragraph_alignment_match_and_mismatch(self):
        session, _ = open_session()
        session.builder.add_heading("1 New", level=1)
        session.builder.add_paragraph("Body", alignment="START")
        checks = self._verify_with(session, self._body_payload("START"))
        self.assertTrue(checks["alignment_ok"])
        checks = self._verify_with(session, self._body_payload("CENTER"))
        self.assertFalse(checks["alignment_ok"])

    def test_explicit_heading_alignment(self):
        session, _ = open_session()
        session.builder.add_heading(
            "1 New",
            level=1,
            paragraph_style=ParagraphStyle(alignment="CENTER"),
        )
        elements, title, heading, _old = base_elements()
        head = _paragraph("1 New", start=heading["startIndex"], style="HEADING_1")
        head["paragraph"]["paragraphStyle"]["alignment"] = "CENTER"
        checks = self._verify_with(session, [head])
        self.assertTrue(checks["alignment_ok"])
        head["paragraph"]["paragraphStyle"]["alignment"] = "END"
        checks = self._verify_with(session, [head])
        self.assertFalse(checks["alignment_ok"])

    def test_explicit_list_alignment(self):
        session, _ = open_session()
        session.builder.add_heading("1 New", level=1)
        session.builder.add_bullet_list(
            ["item"],
            style=ListStyle(
                paragraph_style=ParagraphStyle(alignment="END")
            ),
        )
        elements, title, heading, _old = base_elements()
        head = _paragraph("1 New", start=heading["startIndex"], style="HEADING_1")
        item = _paragraph("item", start=head["endIndex"])
        item["paragraph"]["bullet"] = {"listId": "kix.x", "nestingLevel": 0}
        item["paragraph"]["paragraphStyle"]["alignment"] = "END"
        checks = self._verify_with(session, [head, item])
        self.assertTrue(checks["alignment_ok"])
        item["paragraph"]["paragraphStyle"]["alignment"] = "START"
        checks = self._verify_with(session, [head, item])
        self.assertFalse(checks["alignment_ok"])

    def test_explicit_caption_alignment(self):
        session, _ = open_session()
        session.builder.add_heading("1 New", level=1)
        session.builder.add_table_caption(
            "Table 1.",
            "Description",
            style=CaptionStyle(
                paragraph_style=ParagraphStyle(alignment="START")
            ),
        )
        elements, title, heading, _old = base_elements()
        head = _paragraph("1 New", start=heading["startIndex"], style="HEADING_1")
        caption = _paragraph(
            "Table 1. - Description", start=head["endIndex"]
        )
        caption["paragraph"]["paragraphStyle"]["alignment"] = "START"
        checks = self._verify_with(session, [head, caption])
        self.assertTrue(checks["alignment_ok"])
        caption["paragraph"]["paragraphStyle"]["alignment"] = "CENTER"
        checks = self._verify_with(session, [head, caption])
        self.assertFalse(checks["alignment_ok"])

    def test_missing_matched_paragraph_sets_false_without_raising(self):
        session, _ = open_session()
        session.builder.add_heading("1 New", level=1)
        session.builder.add_paragraph("Body")
        elements, title, heading, _old = base_elements()
        head = _paragraph("1 New", start=heading["startIndex"], style="HEADING_1")
        other = _paragraph("Other", start=head["endIndex"])
        other["paragraph"]["paragraphStyle"]["alignment"] = "JUSTIFIED"
        checks = self._verify_with(session, [head, other])
        self.assertFalse(checks["alignment_ok"])
        self.assertIn("alignment_ok", checks)

    def test_default_caption_without_alignment_is_not_checked(self):
        session, _ = open_session()
        session.builder.add_heading("1 New", level=1)
        session.builder.add_paragraph("Body")
        session.builder.add_table_caption("Table 1", "Caption.")
        elements, title, heading, _old = base_elements()
        head = _paragraph("1 New", start=heading["startIndex"], style="HEADING_1")
        body = _paragraph("Body", start=head["endIndex"])
        body["paragraph"]["paragraphStyle"]["alignment"] = "JUSTIFIED"
        caption = _paragraph("Table 1 — Caption", start=body["endIndex"])
        checks = self._verify_with(session, [head, body, caption])
        self.assertTrue(checks["alignment_ok"])


class StyledSavePipelineTests(unittest.TestCase):
    def _build_elements(self):
        elements, title, heading, _old = base_elements()
        marker = heading["startIndex"]
        head = _paragraph("1 Styled", start=marker, style="HEADING_1")
        body = _paragraph("Styled body.", start=head["endIndex"])
        table = _table_element(body["endIndex"], [["", ""], ["", ""]])
        glossary = _table_element(table["endIndex"], [["", ""]])
        tail = {
            "startIndex": glossary["endIndex"],
            "endIndex": glossary["endIndex"] + 1,
            "sectionBreak": {},
        }
        return elements, [title, head, body, table, glossary, tail]

    def test_styled_requests_survive_two_pass_save(self):
        elements, after_structure = self._build_elements()
        session, _ = open_session()
        session.builder.add_heading(
            "1 Styled",
            level=1,
            text_style=TextStyle(font_family="Arial", font_size=14),
        )
        session.builder.add_paragraph(
            "Styled body.",
            text_style=TextStyle(font_family="Arial", font_size=11),
            paragraph_style=ParagraphStyle(alignment="START"),
        )
        session.builder.add_table(
            ["H1", "H2"],
            [["a", "b"]],
            style=TableStyle(
                body_cell_style=TableCellStyle(
                    border=BorderStyle(width=0.25),
                    padding_left=4,
                    content_alignment="MIDDLE",
                )
            ),
        )
        session.builder.add_table(
            [],
            [["CPU", "Central unit"]],
            header_rows=0,
            style=TableStyle(
                body_text_style=TextStyle(font_size=10)
            ),
            first_column_text_style=TextStyle(bold=True),
            column_widths=[120, 331.28],
        )
        seen = []

        def fake_run(arguments, **kwargs):
            seen.append(arguments)
            return run_result(payload_with(after_structure, "r9"))

        payloads = [
            payload_with(elements, "r1"),
            payload_with(after_structure, "r2"),
            payload_with(after_structure, "r3"),
            payload_with(after_structure, "r4"),
        ]
        with patch(
            "gwscli_wrapper.writing_docs.document_writer.shutil.which",
            return_value="gwscli",
        ), patch(
            "gwscli_wrapper.writing_docs.document_writer.subprocess.run",
            side_effect=fake_run,
        ), patch(
            "gwscli_wrapper.writing_docs.document_writer._fetch_resource",
            side_effect=payloads,
        ):
            session.save()
        batches = []
        revisions = []
        for arguments in seen:
            requests = []
            for index, token in enumerate(arguments):
                if token == "--requests":
                    requests.append(json.loads(arguments[index + 1]))
                if token == "--writeControl":
                    control = json.loads(arguments[index + 1])
                    revisions.append(control["requiredRevisionId"])
            batches.append(requests)
        self.assertEqual(len(batches), 3)
        self.assertEqual(revisions, ["r1", "r2", "r3"])
        self.assertTrue(
            any("insertText" in request for request in batches[0])
        )
        style_batch = batches[2]
        self.assertTrue(
            any(
                request.get("updateTextStyle", {})
                .get("textStyle", {})
                .get("weightedFontFamily")
                == {"fontFamily": "Arial"}
                for request in style_batch
            )
        )
        self.assertTrue(
            any(
                request.get("updateTableCellStyle", {})
                .get("tableCellStyle", {})
                .get("contentAlignment")
                == "MIDDLE"
                for request in style_batch
            )
        )
        self.assertTrue(
            any(
                request.get("updateTableColumnProperties", {})
                .get("columnIndices")
                == [0]
                for request in style_batch
            )
        )
        self.assertTrue(
            any(
                request.get("updateTableColumnProperties", {})
                .get("columnIndices")
                == [1]
                for request in style_batch
            )
        )
        kinds = [next(iter(request)) for request in style_batch]
        self.assertEqual(
            kinds[:5],
            [
                "deleteParagraphBullets",
                "updateParagraphStyle",
                "updateTextStyle",
                "updateParagraphStyle",
                "updateTextStyle",
            ],
        )
        self.assertEqual(
            style_batch[4]["updateTextStyle"]["textStyle"],
            {
                "fontSize": {"magnitude": 11, "unit": "PT"},
                "weightedFontFamily": {"fontFamily": "Arial"},
            },
        )


if __name__ == "__main__":
    unittest.main()
