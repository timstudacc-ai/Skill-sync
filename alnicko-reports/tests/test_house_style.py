"""Offline tests for HouseStyle formatting presets."""

import dataclasses
import unittest

from gwscli_wrapper.styles import (
    BorderStyle,
    CaptionStyle,
    ListStyle,
    ParagraphStyle,
    TableCellStyle,
    TableStyle,
    TextStyle,
)

from alnicko_reports import AlnickoReportError, HouseStyle


class HouseStyleDefaultsTests(unittest.TestCase):
    def test_body_profiles(self):
        style = HouseStyle()
        self.assertIsNone(style.font_family)
        self.assertEqual(style.body_text_style, TextStyle(font_size=11.0))
        self.assertEqual(
            style.body_paragraph_style,
            ParagraphStyle(alignment="JUSTIFIED"),
        )

    def test_heading_sizes_and_inheritance(self):
        style = HouseStyle()
        expected = {1: 16.0, 2: 14.0, 3: 12.0, 4: None, 5: None, 6: None}
        for level, size in expected.items():
            with self.subTest(level=level):
                self.assertEqual(
                    style.heading_text_style(level),
                    TextStyle(font_size=size),
                )
        for bad in (0, 7, True, "1"):
            with self.subTest(level=bad):
                with self.assertRaises(AlnickoReportError):
                    style.heading_text_style(bad)

    def test_caption_profiles(self):
        style = HouseStyle()
        expected_label = TextStyle(
            font_size=11.0, bold=True, italic=False
        )
        expected_description = TextStyle(
            font_size=11.0, bold=False, italic=False
        )
        table_caption = style.table_caption_style
        self.assertIsInstance(table_caption, CaptionStyle)
        self.assertEqual(table_caption.label_text_style, expected_label)
        self.assertEqual(
            table_caption.description_text_style, expected_description
        )
        self.assertEqual(
            table_caption.paragraph_style,
            ParagraphStyle(
                alignment="START",
                indent_first_line=0.0,
                indent_start=0.0,
            ),
        )
        figure_caption = style.figure_caption_style
        self.assertEqual(figure_caption.label_text_style, expected_label)
        self.assertEqual(
            figure_caption.description_text_style, expected_description
        )
        self.assertEqual(
            figure_caption.paragraph_style,
            ParagraphStyle(
                alignment="CENTER",
                indent_first_line=0.0,
                indent_start=0.0,
            ),
        )

    def test_data_table_profile(self):
        style = HouseStyle()
        table_style = style.data_table_style
        self.assertIsInstance(table_style, TableStyle)
        self.assertEqual(
            table_style.header_text_style,
            TextStyle(font_size=10.0, bold=True),
        )
        self.assertEqual(
            table_style.body_text_style,
            TextStyle(font_size=10.0),
        )
        cell_paragraph = ParagraphStyle(
            alignment="START",
            indent_first_line=0.0,
            indent_start=0.0,
            space_above=0.0,
            space_below=0.0,
        )
        self.assertEqual(table_style.header_paragraph_style, cell_paragraph)
        self.assertEqual(table_style.body_paragraph_style, cell_paragraph)
        border = BorderStyle(
            width=0.5,
            color=(0.0, 0.0, 0.0),
            dash_style="SOLID",
        )
        self.assertEqual(
            table_style.header_cell_style,
            TableCellStyle(
                background_color=(0.85, 0.85, 0.85),
                border=border,
            ),
        )
        self.assertEqual(
            table_style.body_cell_style,
            TableCellStyle(border=border),
        )
        self.assertTrue(table_style.pin_header_row)

    def test_glossary_table_profile(self):
        style = HouseStyle()
        table_style = style.glossary_table_style
        self.assertEqual(
            table_style.body_text_style,
            TextStyle(font_size=10.0),
        )
        self.assertEqual(
            table_style.body_paragraph_style,
            ParagraphStyle(
                alignment="START",
                indent_first_line=0.0,
                indent_start=0.0,
                space_above=0.0,
                space_below=0.0,
            ),
        )
        self.assertEqual(
            table_style.body_cell_style,
            TableCellStyle(
                border=BorderStyle(
                    width=0.0,
                    color=(0.0, 0.0, 0.0),
                    dash_style="SOLID",
                )
            ),
        )
        self.assertEqual(
            style.glossary_first_column_text_style,
            TextStyle(font_size=10.0, bold=True),
        )

    def test_list_profiles(self):
        style = HouseStyle()
        bullet = style.bullet_list_style
        numbered = style.numbered_list_style
        self.assertIsInstance(bullet, ListStyle)
        self.assertIsInstance(numbered, ListStyle)
        self.assertEqual(bullet.preset, "BULLET_DISC_CIRCLE_SQUARE")
        self.assertEqual(numbered.preset, "NUMBERED_DECIMAL_ALPHA_ROMAN")
        self.assertEqual(bullet.text_style, TextStyle(font_size=11.0))
        self.assertEqual(numbered.text_style, TextStyle(font_size=11.0))

    def test_custom_sizes_and_font_family(self):
        style = HouseStyle(
            font_family="Arial",
            body_font_size=12.0,
            heading_font_sizes=(18.0, 15.0, 13.0, 12.0, 12.0, 12.0),
            caption_font_size=9.5,
            table_font_size=9.0,
        )
        self.assertEqual(
            style.body_text_style,
            TextStyle(font_family="Arial", font_size=12.0),
        )
        self.assertEqual(
            style.heading_text_style(4),
            TextStyle(font_family="Arial", font_size=12.0),
        )
        self.assertEqual(
            style.table_caption_style.label_text_style,
            TextStyle(
                font_family="Arial",
                font_size=9.5,
                bold=True,
                italic=False,
            ),
        )
        self.assertEqual(
            style.data_table_style.header_text_style,
            TextStyle(font_family="Arial", font_size=9.0, bold=True),
        )
        self.assertEqual(
            style.bullet_list_style.text_style,
            TextStyle(font_family="Arial", font_size=12.0),
        )

    def test_validation_and_immutability(self):
        with self.assertRaises(AlnickoReportError):
            HouseStyle(font_family=" ")
        for bad in (0, -1, float("nan"), float("inf"), True, "11"):
            with self.subTest(size=bad):
                with self.assertRaises(AlnickoReportError):
                    HouseStyle(body_font_size=bad)
                with self.assertRaises(AlnickoReportError):
                    HouseStyle(caption_font_size=bad)
                with self.assertRaises(AlnickoReportError):
                    HouseStyle(table_font_size=bad)
        with self.assertRaises(AlnickoReportError):
            HouseStyle(heading_font_sizes=(16.0, 14.0))
        with self.assertRaises(AlnickoReportError):
            HouseStyle(heading_font_sizes=(16.0, 14.0, 12.0, -1.0, None, None))
        with self.assertRaises(dataclasses.FrozenInstanceError):
            HouseStyle().body_font_size = 12.0


if __name__ == "__main__":
    unittest.main()
