"""Offline tests for AlnickoReportWriter block emission."""

import unittest
from unittest.mock import Mock, patch

from gwscli_wrapper.styles import TextStyle
from gwscli_wrapper.writing_docs import DocumentSession

from alnicko_reports import (
    AlnickoReportError,
    AlnickoReportWriter,
    HouseStyle,
)


def _session():
    return DocumentSession(
        "doc-1",
        tab_id=None,
        start_marker=None,
        timeout=30,
    )


class ReportWriterBlockTests(unittest.TestCase):
    def test_construction_performs_no_write(self):
        session = _session()
        session.save = Mock(side_effect=AssertionError("save called"))
        session.verify = Mock(side_effect=AssertionError("verify called"))
        writer = AlnickoReportWriter(session)
        self.assertIsInstance(writer, AlnickoReportWriter)
        self.assertEqual(session.blocks, [])

    def test_heading_levels_use_house_sizes_and_allow_any_order(self):
        session = _session()
        writer = AlnickoReportWriter(session)
        writer.heading("6. Conclusions", level=1)
        writer.heading("1. Introduction", level=1)
        writer.heading("1.1. Detail", level=2)
        writer.heading("1.1.1. Detail", level=3)
        writer.heading("Deep 4", level=4)
        writer.heading("Deep 5", level=5)
        writer.heading("Deep 6", level=6)
        self.assertEqual(
            [block["text"] for block in session.blocks],
            [
                "6. Conclusions",
                "1. Introduction",
                "1.1. Detail",
                "1.1.1. Detail",
                "Deep 4",
                "Deep 5",
                "Deep 6",
            ],
        )
        self.assertEqual(
            [block["level"] for block in session.blocks],
            [1, 1, 2, 3, 4, 5, 6],
        )
        expected_sizes = [16.0, 16.0, 14.0, 12.0, None, None, None]
        for block, size in zip(session.blocks, expected_sizes):
            self.assertEqual(block["type"], "heading")
            self.assertEqual(block["text_style"], TextStyle(font_size=size))

    def test_paragraph_and_linked_paragraph(self):
        session = _session()
        writer = AlnickoReportWriter(session)
        writer.paragraph("Body text")
        writer.paragraph("Centered text", alignment="CENTER")
        writer.linked_paragraph(
            ["See ", ("the task", "https://example.test/task")],
            alignment="START",
        )
        first, second, third = session.blocks
        self.assertEqual(
            first,
            {
                "type": "paragraph",
                "text": "Body text",
                "bold": False,
                "italic": False,
                "alignment": "JUSTIFIED",
                "text_style": TextStyle(font_size=11.0),
            },
        )
        self.assertEqual(second["alignment"], "CENTER")
        self.assertEqual(third["type"], "hyperlink_paragraph")
        self.assertEqual(third["alignment"], "START")
        self.assertEqual(
            third["runs"],
            [
                {"text": "See ", "url": None},
                {"text": "the task", "url": "https://example.test/task"},
            ],
        )
        self.assertEqual(third["text_style"], TextStyle(font_size=11.0))

    def test_data_table_emits_caption_then_formatted_table(self):
        session = _session()
        writer = AlnickoReportWriter(session)
        style = HouseStyle()
        writer.data_table(
            ["Name", "Value"],
            [["A", "1"]],
            caption_label="Table 1.",
            caption_description="Measured values",
            column_widths=[100.0, 200.0],
        )
        caption_block, table_block = session.blocks
        self.assertEqual(caption_block["type"], "table_caption")
        self.assertEqual(caption_block["label"], "Table 1.")
        self.assertEqual(caption_block["description"], "Measured values")
        self.assertEqual(caption_block["style"], style.table_caption_style)
        self.assertEqual(table_block["type"], "table")
        self.assertEqual(table_block["headers"], ["Name", "Value"])
        self.assertEqual(table_block["rows"], [["A", "1"]])
        self.assertEqual(table_block["column_widths"], [100.0, 200.0])
        self.assertEqual(table_block["style"], style.data_table_style)
        self.assertNotIn("header_rows", table_block)

    def test_data_table_requires_caption_text(self):
        session = _session()
        writer = AlnickoReportWriter(session)
        for label, description in (
            ("", "Description"),
            (" ", "Description"),
            ("Table 1.", ""),
            ("Table 1.", " "),
            (None, "Description"),
        ):
            with self.subTest(label=label, description=description):
                with self.assertRaises(AlnickoReportError):
                    writer.data_table(
                        ["H"],
                        [["v"]],
                        caption_label=label,
                        caption_description=description,
                    )
        self.assertEqual(session.blocks, [])

    def test_glossary_table_is_captionless_borderless_and_bold_first_column(self):
        session = _session()
        writer = AlnickoReportWriter(session)
        style = HouseStyle()
        writer.glossary_table(
            [("Nav2", "ROS 2 navigation stack"), ("EKF", "Extended Kalman filter")],
            column_widths=[120.0, 300.0],
        )
        self.assertEqual(len(session.blocks), 1)
        block = session.blocks[0]
        self.assertEqual(block["type"], "table")
        self.assertEqual(block["headers"], [])
        self.assertEqual(
            block["rows"],
            [
                ["Nav2", "ROS 2 navigation stack"],
                ["EKF", "Extended Kalman filter"],
            ],
        )
        self.assertEqual(block["header_rows"], 0)
        self.assertEqual(block["column_widths"], [120.0, 300.0])
        self.assertEqual(block["style"], style.glossary_table_style)
        self.assertEqual(
            block["first_column_text_style"],
            TextStyle(font_size=10.0, bold=True),
        )

    def test_glossary_table_validation(self):
        writer = AlnickoReportWriter(_session())
        bad_entries = [
            [],
            [("Term", "")],
            [("", "Definition")],
            [("Term", "Definition.")],
            [("Term.", "Definition")],
            [("Term", "Definition .")],
            [("only-one",)],
            [("a", "b", "c")],
            "not pairs",
        ]
        for entries in bad_entries:
            with self.subTest(entries=entries):
                with self.assertRaises(AlnickoReportError):
                    writer.glossary_table(entries)

    def test_figure_centers_image_and_caption_without_network(self):
        session = _session()
        writer = AlnickoReportWriter(session)
        style = HouseStyle()
        with patch.object(
            session.builder,
            "add_image",
            return_value=session,
        ) as add_image:
            writer.figure(
                "/tmp/plot.png",
                caption_label="Figure 1.",
                caption_description="Measured response",
                name="plot.png",
                alt="Response plot",
                max_width_pt=300.0,
            )
        add_image.assert_called_once_with(
            "/tmp/plot.png",
            "plot.png",
            alt="Response plot",
            max_width_pt=300.0,
            alignment="CENTER",
        )
        self.assertEqual(len(session.blocks), 1)
        caption = session.blocks[0]
        self.assertEqual(caption["type"], "figure_caption")
        self.assertEqual(caption["label"], "Figure 1.")
        self.assertEqual(caption["description"], "Measured response")
        self.assertEqual(caption["style"], style.figure_caption_style)

    def test_figure_validates_caption_before_upload(self):
        session = _session()
        writer = AlnickoReportWriter(session)
        with patch.object(session.builder, "add_image") as add_image:
            with self.assertRaises(AlnickoReportError):
                writer.figure(
                    "/tmp/plot.png",
                    caption_label="",
                    caption_description="Description",
                )
        add_image.assert_not_called()
        self.assertEqual(session.blocks, [])

    def test_lists_and_page_break(self):
        session = _session()
        writer = AlnickoReportWriter(session)
        style = HouseStyle()
        writer.bullet_list(["one", "two"])
        writer.numbered_list(["first", "second"])
        writer.link_list(
            [("Task", "https://example.test/task")],
            ordered=True,
        )
        writer.link_list(
            [("Task", "https://example.test/task")],
            ordered=False,
        )
        writer.page_break()
        bullet, numbered, linked_ordered, linked_bullet, page_break = session.blocks
        self.assertEqual(bullet["type"], "bullet_list")
        self.assertEqual(bullet["style"], style.bullet_list_style)
        self.assertEqual(numbered["type"], "numbered_list")
        self.assertEqual(numbered["style"], style.numbered_list_style)
        self.assertEqual(linked_ordered["type"], "hyperlink_list")
        self.assertTrue(linked_ordered["ordered"])
        self.assertEqual(
            linked_ordered["style"], style.numbered_list_style
        )
        self.assertFalse(linked_bullet["ordered"])
        self.assertEqual(
            linked_bullet["style"], style.bullet_list_style
        )
        self.assertEqual(page_break, {"type": "page_break"})

    def test_save_and_verify_delegate_only_when_called(self):
        session = _session()
        session.save = Mock(return_value={"document_id": "doc-1", "revision_id": "r2"})
        session.verify = Mock(return_value={"openable": True})
        writer = AlnickoReportWriter(session)
        session.save.assert_not_called()
        session.verify.assert_not_called()
        self.assertEqual(
            writer.save(),
            {"document_id": "doc-1", "revision_id": "r2"},
        )
        session.save.assert_called_once_with()
        self.assertEqual(writer.verify(), {"openable": True})
        session.verify.assert_called_once_with()

    def test_open_delegates_to_document_session_open(self):
        session = _session()
        with patch(
            "alnicko_reports.report_writer.DocumentSession.open",
            return_value=session,
        ) as open_session:
            writer = AlnickoReportWriter.open(
                "doc-9",
                style=HouseStyle(body_font_size=12.0),
                start_marker="1. Introduction",
                tab_id="tab-1",
                timeout=45,
                executable="/bin/gwscli",
            )
        open_session.assert_called_once_with(
            "doc-9",
            start_marker="1. Introduction",
            tab_id="tab-1",
            timeout=45,
            executable="/bin/gwscli",
        )
        writer.paragraph("Body")
        self.assertEqual(
            session.blocks[0]["text_style"], TextStyle(font_size=12.0)
        )

    def test_invalid_style_type_rejected(self):
        with self.assertRaises(AlnickoReportError):
            AlnickoReportWriter(_session(), style="not-a-style")
        with self.assertRaises(AlnickoReportError):
            AlnickoReportWriter.open("doc-1", style="not-a-style")


if __name__ == "__main__":
    unittest.main()
