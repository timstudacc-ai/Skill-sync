"""Offline tests for gwscli_wrapper.document_writer (no network, no auth login)."""

import copy
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from gwscli_wrapper.writing_docs import document_writer as writer
from gwscli_wrapper.reading_docs import GwscliError
from gwscli_wrapper.verification_docs import DocumentVerifier, OrphanedCommentTracker
from gwscli_wrapper.writer_common import (
    NUMBERED_PRESET,
    _caption_full_text,
    _utf16_len,
)
from gwscli_wrapper.building_docs import (
    HyperlinkBuilder,
    ImageBuilder,
    ImageIdResolver,
    ImageLoader,
    ImageSizeResolver,
    Size,
)
from gwscli_wrapper.rendering_docs import (
    HyperlinkWriter,
    ListWriter,
    ParagraphWriter,
)
from gwscli_wrapper.rendering_docs.image_renderer import ImageRenderer
from gwscli_wrapper.styles import (
    BorderStyle,
    TableCellStyle,
    TableStyle,
    TextStyle,
)


def _paragraph(
    text,
    *,
    start,
    style="NORMAL_TEXT",
    bullet=None,
):
    elements = []
    cursor = start
    for chunk in text.split("\n"):
        piece = chunk + "\n"
        elements.append(
            {
                "startIndex": cursor,
                "endIndex": cursor + len(piece),
                "textRun": {"content": piece},
            }
        )
        cursor += len(piece)
    paragraph: dict = {
        "paragraphStyle": {"namedStyleType": style},
        "elements": elements,
    }
    if bullet is not None:
        paragraph["bullet"] = bullet
    return {
        "startIndex": start,
        "endIndex": cursor,
        "paragraph": paragraph,
    }


def _table_element(start, rows_text):
    cursor = start
    table_rows = []
    for row_text in rows_text:
        cells = []
        for cell_text in row_text:
            cell_start = cursor
            cell_elements = []
            for chunk in cell_text.split("\n"):
                piece = chunk + "\n"
                cell_elements.append(
                    {
                        "startIndex": cursor,
                        "endIndex": cursor + len(piece),
                        "textRun": {"content": piece},
                    }
                )
                cursor += len(piece)
            cells.append(
                {
                    "content": [
                        {
                            "startIndex": cell_start,
                            "endIndex": cursor,
                            "paragraph": {
                                "paragraphStyle": {"namedStyleType": "NORMAL_TEXT"},
                                "elements": cell_elements,
                            },
                        }
                    ]
                }
            )
        table_rows.append({"tableCells": cells})
    return {
        "startIndex": start,
        "endIndex": cursor,
        "table": {"tableRows": table_rows},
    }


def base_elements():
    title = _paragraph("Corporate title", start=1, style="TITLE")
    heading = _paragraph("1 Introduction", start=title["endIndex"], style="HEADING_1")
    old_body = _paragraph(
        "Old generated text", start=heading["endIndex"], style="NORMAL_TEXT"
    )
    tail = {"startIndex": old_body["endIndex"], "endIndex": old_body["endIndex"] + 1,
            "sectionBreak": {}}
    return [title, heading, old_body, tail], title, heading, old_body


def after_delete(elements):
    _title, heading, *_rest = elements
    return [
        elements[0],
        _paragraph("", start=heading["startIndex"]),
    ]


def generated_elements(elements, texts, *, styles=None):
    _title, heading, *_rest = elements
    result = [elements[0]]
    cursor = heading["startIndex"]
    style_list = styles or ["NORMAL_TEXT"] * len(texts)
    for text, style in zip(texts, style_list):
        element = _paragraph(text, start=cursor, style=style)
        result.append(element)
        cursor = element["endIndex"]
    result.append(
        {
            "startIndex": cursor,
            "endIndex": cursor + 1,
            "sectionBreak": {},
        }
    )
    return result


def payload_with(elements, revision="r1"):
    return {
        "content": {
            "documentId": "doc-1",
            "revisionId": revision,
            "documentStyle": {
                "pageSize": {
                    "width": {"magnitude": 500, "unit": "PT"},
                    "height": {"magnitude": 700, "unit": "PT"},
                },
                "marginLeft": {"magnitude": 50, "unit": "PT"},
                "marginRight": {"magnitude": 50, "unit": "PT"},
            },
            "body": {"content": copy.deepcopy(elements)},
        }
    }


def run_result(payload, code=0, stderr=""):
    return subprocess.CompletedProcess(
        args=[], returncode=code, stdout=json.dumps(payload), stderr=stderr
    )


def _make_image(path, size=(96, 48), dpi=None):
    from PIL import Image

    image = Image.new("RGB", size, "white")
    if dpi is None:
        image.save(path)
    else:
        image.save(path, dpi=(dpi, dpi))


def _image_paragraph(start, object_id="kix.1"):
    return {
        "startIndex": start,
        "endIndex": start + 2,
        "paragraph": {
            "paragraphStyle": {"namedStyleType": "NORMAL_TEXT", "alignment": "CENTER"},
            "elements": [
                {
                    "startIndex": start,
                    "endIndex": start + 1,
                    "inlineObjectElement": {"inlineObjectId": object_id},
                },
                {
                    "startIndex": start + 1,
                    "endIndex": start + 2,
                    "textRun": {"content": "\n"},
                },
            ],
        },
    }


def _image_block(**overrides):
    block = {
        "type": "image",
        "path": "/tmp/figure.png",
        "name": "Figure 1 - Throughput",
        "alt": "",
        "width_pt": 360.0,
        "height_pt": 202.5,
        "uri": "https://drive.google.com/uc?export=download&id=file-1",
        "drive_file_id": "file-1",
        "alignment": "CENTER",
    }
    block.update(overrides)
    return block


def open_session(elements=None, **kwargs):
    elements = elements if elements is not None else base_elements()[0]
    params = {"timeout": 30}
    params.update(kwargs)
    with patch("gwscli_wrapper.writing_docs.document_writer.run_gwscli_json",
               return_value=payload_with(elements)) as mocked:
        session = writer.DocumentSession.open("doc-1", **params)
    return session, mocked


class NewDocumentTests(unittest.TestCase):
    def test_detects_first_heading_one(self):
        session, _ = open_session()
        self.assertEqual(session.regen_element_pos, 1)
        self.assertEqual(
            session.regen_start_index, base_elements()[2]["startIndex"]
        )
        self.assertEqual(session.front_element_count, 1)
        self.assertIsNotNone(session.revision_id)

    def test_custom_start_marker(self):
        elements, title, heading, old_body = base_elements()
        session, _ = open_session(elements, start_marker="Old generated")
        self.assertEqual(session.regen_start_index, old_body["startIndex"])
        self.assertEqual(session.front_element_count, 2)

    def test_missing_heading_raises(self):
        elements = [_paragraph("Only body", start=1)]
        with self.assertRaisesRegex(GwscliError, "HEADING_1"):
            open_session(elements)

    def test_marker_not_found_raises(self):
        with self.assertRaisesRegex(GwscliError, "start_marker"):
            open_session(start_marker="absent marker")

    def test_table_of_contents_heading_ignored(self):
        toc_inner = _paragraph("TOC entry", start=50, style="HEADING_1")
        elements, title, heading, old_body = base_elements()
        toc = {
            "startIndex": 1000,
            "endIndex": 1010,
            "tableOfContents": {"content": [toc_inner]},
        }
        session, _ = open_session([title, toc, heading, old_body])
        self.assertEqual(session.regen_element_pos, 2)

    def test_multi_tab_requires_tab_id(self):
        elements, *_ = base_elements()
        tabbed = {
            "content": {
                "documentId": "doc-1",
                "revisionId": "r1",
                "tabs": [
                    {
                        "tabProperties": {"tabId": "t1"},
                        "documentTab": {"body": {"content": copy.deepcopy(elements)}},
                    },
                    {
                        "tabProperties": {"tabId": "t2"},
                        "documentTab": {"body": {"content": copy.deepcopy(elements)}},
                    },
                ],
            }
        }
        with patch(
            "gwscli_wrapper.writing_docs.document_writer.run_gwscli_json", return_value=tabbed
        ):
            with self.assertRaisesRegex(GwscliError, "explicit tab_id"):
                writer.DocumentSession.open("doc-1")
            session = writer.DocumentSession.open("doc-1", tab_id="t2")
        self.assertEqual(session.tab_id, "t2")

    def test_no_network_writes_in_builders(self):
        session, mocked = open_session()
        mocked.reset_mock()
        session.builder.add_heading("1 Second", level=1)
        session.builder.add_paragraph("Body.")
        session.builder.add_bullet_list(["a", ("b", "!")])
        session.builder.add_numbered_list(["x"])
        session.builder.add_table_caption("Table 1", "Caption.")
        session.builder.add_figure_caption("Figure 1", "Caption.")
        session.builder.add_table(["H1", "H2"], [["a", "b"]])
        session.builder.add_table(
            [],
            [["term", "definition"]],
            header_rows=0,
        )
        session.builder.add_page_break()
        mocked.assert_not_called()
        self.assertEqual(len(session.blocks), 9)

    def test_is_error_payload_rejected(self):
        with patch(
            "gwscli_wrapper.writing_docs.document_writer.run_gwscli_json",
            return_value={"isError": True, "message": "denied"},
        ):
            with self.assertRaisesRegex(GwscliError, "reported an error"):
                writer.DocumentSession.open("doc-1")

    def test_no_auth_login_invoked(self):
        session, _ = open_session()
        session.builder.add_heading("1 H", level=1)
        with patch("gwscli_wrapper.writing_docs.document_writer.shutil.which",
                   return_value="gwscli"), patch(
            "gwscli_wrapper.writing_docs.document_writer.subprocess.run"
        ) as run, patch(
            "gwscli_wrapper.writing_docs.document_writer._fetch_resource",
            return_value=payload_with(base_elements()[0]),
        ):
            run.return_value = run_result({"isError": True, "message": "denied"})
            with self.assertRaises(GwscliError):
                session.save()
            self.assertTrue(run.call_args_list)
            for call in run.call_args_list:
                self.assertNotIn("auth", " ".join(call.args[0]))
                self.assertNotIn("login", " ".join(call.args[0]))


class BuilderValidationTests(unittest.TestCase):
    def setUp(self):
        self.session, _ = open_session()

    def test_heading_levels(self):
        self.session.builder.add_heading("Title text", level=3)
        self.assertEqual(self.session.blocks[-1]["level"], 3)
        with self.assertRaises(GwscliError):
            self.session.builder.add_heading("Bad", level=9)

    def test_paragraph_alignment_and_emphasis(self):
        self.session.builder.add_paragraph(
            "Text", bold=True, italic=True, alignment="justified"
        )
        self.assertEqual(self.session.blocks[-1]["alignment"], "JUSTIFIED")
        with self.assertRaises(GwscliError):
            self.session.builder.add_paragraph("Text", alignment="SIDEWAYS")

    def test_table_row_width_validation(self):
        with self.assertRaisesRegex(GwscliError, "same number"):
            self.session.builder.add_table(["A", "B"], [["only-one"]])
        with self.assertRaisesRegex(GwscliError, "column_widths"):
            self.session.builder.add_table(
                ["A", "B"], [["a", "b"]], column_widths=[100]
            )


class Utf16Tests(unittest.TestCase):
    def test_counts_surrogate_pairs_and_cyrillic(self):
        self.assertEqual(_utf16_len("abc"), 3)
        self.assertEqual(_utf16_len("Привет"), 6)
        self.assertEqual(_utf16_len("😀"), 2)


class CaptionTests(unittest.TestCase):
    def test_uses_hyphen_between_label_and_description(self):
        block = {"label": "Table 1.", "description": "Results"}
        self.assertEqual(_caption_full_text(block), "Table 1. - Results")


class SavePipelineTests(unittest.TestCase):
    def _second_pass_state(self):
        elements, title, heading, old_body = base_elements()
        old_table = _table_element(old_body["endIndex"], [["H1", "H2"], ["a", "b"]])
        tail = {
            "startIndex": old_table["endIndex"],
            "endIndex": old_table["endIndex"] + 1,
            "sectionBreak": {},
        }
        return [title, heading, old_body, old_table, tail], title, heading

    def _run_save(self, build, read_payloads):
        session, _ = open_session()
        build(session)
        states = list(read_payloads)

        def fake_run(arguments, **kwargs):
            payload = states.pop(0) if states else read_payloads[-1]
            return run_result(payload)

        with patch("gwscli_wrapper.writing_docs.document_writer.shutil.which",
                   return_value="gwscli"), patch(
            "gwscli_wrapper.writing_docs.document_writer.subprocess.run",
            side_effect=fake_run,
        ) as run:
            with patch(
                "gwscli_wrapper.writing_docs.document_writer._fetch_resource",
                side_effect=list(read_payloads),
            ):
                result = session.save()
        return session, result, run

    def test_save_uses_revision_and_reverse_deletes(self):
        elements, title, heading, old_body = base_elements()

        def build(session):
            session.builder.add_heading("1 New section", level=1)
            session.builder.add_paragraph("New body.")

        after = generated_elements(
            elements,
            ["1 New section", "New body."],
            styles=["HEADING_1", "NORMAL_TEXT"],
        )
        updated = payload_with(after, "r2")
        session, _ = open_session()
        build(session)
        seen_arguments = []
        seen_kwargs = []

        def fake_run(arguments, **kwargs):
            seen_arguments.append(arguments)
            seen_kwargs.append(kwargs)
            return run_result(updated)

        with patch("gwscli_wrapper.writing_docs.document_writer.shutil.which",
                   return_value="gwscli"), patch(
            "gwscli_wrapper.writing_docs.document_writer.subprocess.run", side_effect=fake_run
        ), patch(
            "gwscli_wrapper.writing_docs.document_writer._fetch_resource",
            side_effect=[
                payload_with(elements),
                payload_with(after, "r2"),
                payload_with(after, "r3"),
            ],
        ):
            session.save()

        self.assertTrue(seen_kwargs)
        for kwargs in seen_kwargs:
            self.assertEqual(kwargs["input"], "ALLOW_ONCE\n")

        first_batch = [
            json.loads(seen_arguments[0][i + 1])
            for i in range(0, len(seen_arguments[0]) - 5, 2)
            if seen_arguments[0][i] == "--requests"
        ]
        # Extract requests properly from interleaved args.
        requests = []
        args = seen_arguments[0]
        for index, token in enumerate(args):
            if token == "--requests":
                requests.append(json.loads(args[index + 1]))
        deletes = [r["deleteContentRange"]["range"]["startIndex"] for r in requests
                   if "deleteContentRange" in r]
        self.assertEqual(deletes, sorted(deletes, reverse=True))
        self.assertIn("--writeControl", args)
        control = json.loads(args[args.index("--writeControl") + 1])
        self.assertEqual(control["requiredRevisionId"], "r1")
        # No delete may start before the marker.
        marker = heading["startIndex"]
        for value in deletes:
            self.assertGreaterEqual(value, marker)

    def test_every_update_call_receives_allow_once(self):
        elements, _title, heading, _old_body = base_elements()

        def build(session):
            session.builder.add_heading("1 Data", level=1)
            session.builder.add_table(["Name", "Value"], [["A", "1"]])

        marker = heading["startIndex"]
        para = _paragraph("1 Data", start=marker, style="HEADING_1")
        table = _table_element(para["endIndex"], [["", ""], ["", ""]])
        tail = {
            "startIndex": table["endIndex"],
            "endIndex": table["endIndex"] + 1,
            "sectionBreak": {},
        }
        after_structure = [elements[0], para, table, tail]
        session, _ = open_session()
        build(session)
        calls = []

        def fake_run(arguments, **kwargs):
            calls.append((arguments, kwargs))
            return run_result(payload_with(after_structure, "r9"))

        with patch("gwscli_wrapper.writing_docs.document_writer.shutil.which",
                   return_value="gwscli"), patch(
            "gwscli_wrapper.writing_docs.document_writer.subprocess.run",
            side_effect=fake_run,
        ), patch(
            "gwscli_wrapper.writing_docs.document_writer._fetch_resource",
            side_effect=[
                payload_with(elements),
                payload_with(after_structure, "r2"),
                payload_with(after_structure, "r3"),
                payload_with(after_structure, "r4"),
            ],
        ):
            session.save()
        self.assertEqual(len(calls), 3)
        for arguments, kwargs in calls:
            self.assertEqual(arguments[1:3], ["docs", "update_doc"])
            self.assertEqual(kwargs["input"], "ALLOW_ONCE\n")

    def test_delete_and_insert_are_same_batch(self):
        elements, _title, _heading, _old_body = base_elements()

        def build(session):
            session.builder.add_heading("1 New section", level=1)
            session.builder.add_paragraph("New body.")

        after = generated_elements(
            elements,
            ["1 New section", "New body."],
            styles=["HEADING_1", "NORMAL_TEXT"],
        )
        session, _ = open_session()
        build(session)
        seen = []

        def fake_run(arguments, **kwargs):
            seen.append(arguments)
            return run_result(payload_with(after, "r9"))

        with patch("gwscli_wrapper.writing_docs.document_writer.shutil.which",
                   return_value="gwscli"), patch(
            "gwscli_wrapper.writing_docs.document_writer.subprocess.run",
            side_effect=fake_run,
        ), patch(
            "gwscli_wrapper.writing_docs.document_writer._fetch_resource",
            side_effect=[
                payload_with(elements),
                payload_with(after, "r2"),
                payload_with(after, "r3"),
            ],
        ):
            session.save()
        batches = [
            [
                json.loads(arguments[index + 1])
                for index, token in enumerate(arguments)
                if token == "--requests"
            ]
            for arguments in seen
        ]
        self.assertEqual(len(batches), 2)
        self.assertTrue(
            any("deleteContentRange" in request for request in batches[0])
        )
        self.assertTrue(any("insertText" in request for request in batches[0]))
        for batch in batches[1:]:
            self.assertFalse(
                any("deleteContentRange" in request for request in batch)
            )

    def test_failed_combined_batch_raises_without_prior_delete(self):
        elements, _title, _heading, _old_body = base_elements()

        def build(session):
            session.builder.add_heading("1 New section", level=1)
            session.builder.add_paragraph("New body.")

        session, _ = open_session()
        build(session)
        seen = []

        def fake_run(arguments, **kwargs):
            seen.append(arguments)
            return subprocess.CompletedProcess(
                args=[], returncode=1, stdout="", stderr="rejected"
            )

        with patch("gwscli_wrapper.writing_docs.document_writer.shutil.which",
                   return_value="gwscli"), patch(
            "gwscli_wrapper.writing_docs.document_writer.subprocess.run",
            side_effect=fake_run,
        ), patch(
            "gwscli_wrapper.writing_docs.document_writer._fetch_resource",
            return_value=payload_with(elements),
        ):
            with self.assertRaises(GwscliError):
                session.save()
        self.assertEqual(len(seen), 1)
        requests = [
            json.loads(seen[0][index + 1])
            for index, token in enumerate(seen[0])
            if token == "--requests"
        ]
        self.assertTrue(
            any("deleteContentRange" in request for request in requests)
        )
        self.assertTrue(any("insertText" in request for request in requests))
        control = json.loads(seen[0][seen[0].index("--writeControl") + 1])
        self.assertEqual(control["requiredRevisionId"], "r1")

    def test_second_save_only_changes_sections(self):
        def build(session):
            session.builder.add_heading("1 Intro", level=1)
            session.builder.add_paragraph("Section 3 changed.")
            session.builder.add_paragraph("Section 4.1 changed.")

        elements, title, heading = self._second_pass_state()
        marker = heading["startIndex"]
        new_head = _paragraph("1 Intro", start=marker, style="HEADING_1")
        new_p1 = _paragraph("Section 3 changed.", start=new_head["endIndex"])
        new_p2 = _paragraph("Section 4.1 changed.", start=new_p1["endIndex"])
        new_tail = {
            "startIndex": new_p2["endIndex"],
            "endIndex": new_p2["endIndex"] + 1,
            "sectionBreak": {},
        }
        after_structure = [title, new_head, new_p1, new_p2, new_tail]
        updated = payload_with(after_structure, "r2")
        session, _ = open_session()
        build(session)
        seen = []

        def fake_run(arguments, **kwargs):
            seen.append(arguments)
            return run_result(updated)

        with patch("gwscli_wrapper.writing_docs.document_writer.shutil.which",
                   return_value="gwscli"), patch(
            "gwscli_wrapper.writing_docs.document_writer.subprocess.run", side_effect=fake_run
        ), patch(
            "gwscli_wrapper.writing_docs.document_writer._fetch_resource",
            side_effect=[
                payload_with(elements),
                payload_with(after_structure, "r2"),
                payload_with(after_structure, "r3"),
            ],
        ):
            session.save()
        body_requests = []
        for args in seen:
            for index, token in enumerate(args):
                if token == "--requests":
                    body_requests.append(json.loads(args[index + 1]))
        for request in body_requests:
            if "deleteContentRange" in request:
                self.assertGreaterEqual(
                    request["deleteContentRange"]["range"]["startIndex"],
                    heading["startIndex"],
                )

    def test_table_requests_use_readback(self):
        elements, title, heading, old_body = base_elements()

        def build(session):
            session.builder.add_heading("1 Data", level=1)
            session.builder.add_table( ["Name", "Value"], [["A", "1"]])

        marker = heading["startIndex"]
        para = _paragraph("1 Data", start=marker, style="HEADING_1")
        table = _table_element(para["endIndex"], [["", ""], ["", ""]])
        tail = {
            "startIndex": table["endIndex"],
            "endIndex": table["endIndex"] + 1,
            "sectionBreak": {},
        }
        after_structure = [title, para, table, tail]
        final = payload_with(after_structure, "r5")
        session, _ = open_session()
        build(session)
        seen = []

        def fake_run(arguments, **kwargs):
            seen.append(arguments)
            return run_result(final)

        with patch("gwscli_wrapper.writing_docs.document_writer.shutil.which",
                   return_value="gwscli"), patch(
            "gwscli_wrapper.writing_docs.document_writer.subprocess.run", side_effect=fake_run
        ), patch(
            "gwscli_wrapper.writing_docs.document_writer._fetch_resource",
            side_effect=[
                payload_with(elements),
                payload_with(after_structure, "r2"),
                payload_with(after_structure, "r3"),
                payload_with(after_structure, "r4"),
            ],
        ):
            session.save()
        dumped = json.dumps(seen)
        self.assertIn("insertTable", dumped)
        self.assertIn("updateTableCellStyle", dumped)
        self.assertIn("pinTableHeaderRows", dumped)
        self.assertIn("D9D9D9".lower() if False else "0.85", dumped)
        self.assertIn("0.5", dumped)

    def test_headerless_table_has_no_header_and_body_styles(self):
        elements, *_ = base_elements()
        session, _ = open_session()
        session.builder.add_table(
            [],
            [["CPU", "Central unit"]],
            header_rows=0,
            style=TableStyle(
                body_cell_style=TableCellStyle(
                    border=BorderStyle(width=0.0)
                )
            ),
            first_column_text_style=TextStyle(bold=True),
        )
        marker = session.regen_start_index
        marker_para = _paragraph("Glossary", start=marker, style="HEADING_1")
        table = _table_element(marker_para["endIndex"], [["", ""]])
        tail = {
            "startIndex": table["endIndex"],
            "endIndex": table["endIndex"] + 1,
            "sectionBreak": {},
        }
        after_structure = [elements[0], marker_para, table, tail]
        seen = []

        def fake_run(arguments, **kwargs):
            seen.append(arguments)
            return run_result(payload_with(after_structure, "r6"))

        with patch("gwscli_wrapper.writing_docs.document_writer.shutil.which",
                   return_value="gwscli"), patch(
            "gwscli_wrapper.writing_docs.document_writer.subprocess.run", side_effect=fake_run
        ), patch(
            "gwscli_wrapper.writing_docs.document_writer._fetch_resource",
            side_effect=[
                payload_with(elements),
                payload_with(after_structure, "r2"),
                payload_with(after_structure, "r3"),
                payload_with(after_structure, "r4"),
            ],
        ):
            session.save()
        dumped = json.dumps(seen)
        self.assertNotIn("pinTableHeaderRows", dumped)
        self.assertNotIn("backgroundColor", dumped)
        self.assertIn("magnitude", dumped)
        self.assertIn("borderTop", dumped)
        parsed = [
            json.loads(args[index + 1])
            for args in seen
            for index, token in enumerate(args)
            if token == "--requests"
        ]
        widths = [
            side["width"]["magnitude"]
            for request in parsed
            if "updateTableCellStyle" in request
            for side in request["updateTableCellStyle"]["tableCellStyle"].values()
            if isinstance(side, dict) and "width" in side
        ]
        self.assertTrue(widths)
        self.assertTrue(all(value == 0 for value in widths))
        bold_requests = [
            request["updateTextStyle"]
            for request in parsed
            if "updateTextStyle" in request
            and request["updateTextStyle"]["textStyle"].get("bold") is True
        ]
        self.assertEqual(len(bold_requests), 1)
        self.assertEqual(bold_requests[0]["range"]["startIndex"], table["table"]["tableRows"][0]["tableCells"][0]["content"][0]["startIndex"])

    def test_cli_errors_surface(self):
        session, _ = open_session()
        session.builder.add_heading("1 H", level=1)
        with patch("gwscli_wrapper.writing_docs.document_writer.shutil.which",
                   return_value=None):
            with self.assertRaisesRegex(GwscliError, "not found on PATH"):
                session.save()
        with patch("gwscli_wrapper.writing_docs.document_writer.shutil.which",
                   return_value="gwscli"), patch(
            "gwscli_wrapper.writing_docs.document_writer.subprocess.run",
            side_effect=subprocess.TimeoutExpired(cmd="gwscli", timeout=1),
        ), patch(
            "gwscli_wrapper.writing_docs.document_writer._fetch_resource",
            return_value=payload_with(base_elements()[0]),
        ):
            with self.assertRaisesRegex(GwscliError, "timed out"):
                session.save()
        with patch("gwscli_wrapper.writing_docs.document_writer.shutil.which",
                   return_value="gwscli"), patch(
            "gwscli_wrapper.writing_docs.document_writer.subprocess.run",
            return_value=subprocess.CompletedProcess(
                args=[], returncode=1, stdout="", stderr="denied"
            ),
        ), patch(
            "gwscli_wrapper.writing_docs.document_writer._fetch_resource",
            return_value=payload_with(base_elements()[0]),
        ):
            with self.assertRaises(GwscliError):
                session.save()
        with patch("gwscli_wrapper.writing_docs.document_writer.shutil.which",
                   return_value="gwscli"), patch(
            "gwscli_wrapper.writing_docs.document_writer.subprocess.run",
            return_value=subprocess.CompletedProcess(
                args=[], returncode=0, stdout="not json", stderr=""
            ),
        ), patch(
            "gwscli_wrapper.writing_docs.document_writer._fetch_resource",
            return_value=payload_with(base_elements()[0]),
        ):
            with self.assertRaisesRegex(GwscliError, "invalid JSON"):
                session.save()


class ScriptRunnerTests(unittest.TestCase):
    def test_script_contract(self):
        elements, *_ = base_elements()
        after = generated_elements(
            elements,
            ["1 Made", "Body."],
            styles=["HEADING_1", "NORMAL_TEXT"],
        )
        script = (
            "def build(document):\n"
            "    document.builder.add_heading('1 Made', level=1)\n"
            "    document.builder.add_paragraph('Body.')\n"
        )
        with patch(
            "gwscli_wrapper.writing_docs.document_writer.run_gwscli_json",
            return_value=payload_with(elements),
        ):
            payloads = [
                payload_with(elements, "r1"),
                payload_with(elements, "r1"),
                payload_with(after, "r2"),
                payload_with(after, "r3"),
            ]
        with patch(
            "gwscli_wrapper.writing_docs.document_writer._fetch_resource", side_effect=payloads
        ), patch("gwscli_wrapper.writing_docs.document_writer.shutil.which",
                 return_value="gwscli"), patch(
            "gwscli_wrapper.writing_docs.document_writer.subprocess.run",
            return_value=run_result(payload_with(elements, "r9")),
        ), patch(
            "gwscli_wrapper.writing_docs.document_writer.DocumentVerifier",
        ):
            import tempfile

            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "gen.py"
                path.write_text(script, encoding="utf-8")
                result = writer.main(
                    ["--document-id", "doc-1", "--script", str(path)]
                )
        self.assertEqual(result, 0)

    def test_auth_failure_guidance(self):
        with patch(
            "gwscli_wrapper.writing_docs.document_writer.DocumentSession.open",
            side_effect=GwscliError("permission denied"),
        ):
            import io
            from contextlib import redirect_stderr

            stderr = io.StringIO()
            with redirect_stderr(stderr):
                result = writer.main(["--document-id", "x", "--script", "y.py"])
            self.assertEqual(result, 1)
            self.assertIn("manually", stderr.getvalue().lower())


class VerifyIntegrityTests(unittest.TestCase):
    def _final_payload(self, elements, revision="r2"):
        return payload_with(elements, revision)

    def test_reports_front_matter_and_formatting(self):
        elements, title, heading, old_body = base_elements()
        new_heading = _paragraph("1 New", start=heading["startIndex"], style="HEADING_1")
        body = _paragraph("Body", start=new_heading["endIndex"],
                          style="NORMAL_TEXT")
        body["paragraph"]["paragraphStyle"]["alignment"] = "JUSTIFIED"
        caption = _paragraph("Table 1 — Caption", start=body["endIndex"])
        caption_runs = caption["paragraph"]["elements"]
        caption_runs[0]["textRun"]["textStyle"] = {"bold": True, "italic": True}
        listed = _paragraph("item", start=caption["endIndex"])
        listed["paragraph"]["bullet"] = {"listId": "kix.x", "nestingLevel": 0}
        table = _table_element(listed["endIndex"], [["H", "V"], ["a", "b"]])
        tail = {"startIndex": table["endIndex"],
                "endIndex": table["endIndex"] + 1, "sectionBreak": {}}
        generated = [new_heading, body, caption, listed, table, tail]
        final_elements = [title, *generated]

        session, _ = open_session()
        session.builder.add_heading("1 New", level=1)
        session.builder.add_paragraph("Body")
        session.builder.add_table_caption("Table 1", "Caption.")
        session.builder.add_bullet_list( ["item"])
        session.builder.add_table( ["H", "V"], [["a", "b"]])
        session.builder.add_page_break()
        # Page break check accepts generated section breaks too.
        with patch("gwscli_wrapper.writing_docs._fetch_resource",
                   return_value=self._final_payload(final_elements)):
            checks = session.verify()
        self.assertTrue(checks["openable"])
        self.assertTrue(checks["front_matter_intact"])
        self.assertTrue(checks["intro_section"])
        self.assertTrue(checks["headings_ok"])
        self.assertTrue(checks["alignment_ok"])
        self.assertTrue(checks["has_tables"])
        self.assertTrue(checks["lists_ok"])
        self.assertTrue(checks["non_list_bullets_ok"])
        self.assertTrue(checks["tables_ok"])

    def test_detects_ordinary_paragraph_with_inherited_bullet(self):
        elements, title, heading, _old_body = base_elements()
        new_heading = _paragraph(
            "1 New", start=heading["startIndex"], style="HEADING_1"
        )
        body = _paragraph(
            "Body", start=new_heading["endIndex"], style="NORMAL_TEXT"
        )
        body["paragraph"]["bullet"] = {"listId": "kix.x", "nestingLevel": 0}
        tail = {
            "startIndex": body["endIndex"],
            "endIndex": body["endIndex"] + 1,
            "sectionBreak": {},
        }
        session, _ = open_session()
        session.builder.add_heading("1 New", level=1)
        session.builder.add_paragraph("Body")
        with patch(
            "gwscli_wrapper.writing_docs._fetch_resource",
            return_value=self._final_payload(
                [title, new_heading, body, tail], "r2"
            ),
        ):
            checks = session.verify()
        self.assertFalse(checks["non_list_bullets_ok"])

    def test_detects_missing_front_matter(self):
        elements, title, heading, old_body = base_elements()
        tampered_title = _paragraph("Changed title", start=1, style="TITLE")
        final_elements = [tampered_title, heading, old_body]
        session, _ = open_session()
        session.builder.add_heading("1 New", level=1)
        with patch("gwscli_wrapper.writing_docs._fetch_resource",
                   return_value=self._final_payload(final_elements, "r9")):
            checks = session.verify()
        self.assertFalse(checks["front_matter_intact"])


class RegressionDefectTests(unittest.TestCase):
    def test_auth_detection_ignores_author_words(self):
        self.assertFalse(writer._is_auth_message("author name missing"))
        self.assertFalse(
            writer._is_auth_message("lastModifyingUserName author field")
        )
        self.assertFalse(writer._is_auth_message("request id 1401 completed"))
        self.assertTrue(writer._is_auth_message("permission denied"))
        self.assertTrue(writer._is_auth_message("HTTP 401"))
        self.assertTrue(writer._is_auth_message("invalid_grant"))

    def test_delete_is_one_range_spanning_interior_section_break(self):
        elements, title, heading, old_body = base_elements()
        interior = {
            "startIndex": old_body["endIndex"],
            "endIndex": old_body["endIndex"] + 1,
            "sectionBreak": {},
        }
        more = _paragraph("More old text", start=interior["endIndex"])
        tail = {
            "startIndex": more["endIndex"],
            "endIndex": more["endIndex"] + 1,
            "sectionBreak": {},
        }
        elements = [title, heading, old_body, interior, more, tail]
        session, _ = open_session()
        session.builder.add_heading("1 New", level=1)
        deletes = session.renderer.compile_delete(
            elements, 1, heading["startIndex"]
        )
        self.assertEqual(len(deletes), 1)
        delete_range = deletes[0]["deleteContentRange"]["range"]
        self.assertEqual(delete_range["startIndex"], heading["startIndex"])
        self.assertEqual(delete_range["endIndex"], tail["startIndex"] - 1)

    def test_delete_without_terminal_break_clamps_to_segment_end_minus_one(self):
        elements, _title, heading, old_body = base_elements()
        elements = elements[:3]
        session, _ = open_session()
        session.builder.add_heading("1 New", level=1)
        deletes = session.renderer.compile_delete(
            elements, 1, heading["startIndex"]
        )
        self.assertEqual(len(deletes), 1)
        delete_range = deletes[0]["deleteContentRange"]["range"]
        self.assertEqual(delete_range["endIndex"], old_body["endIndex"] - 1)

    def test_compile_formatting_resets_bullets_before_list_styles(self):
        elements, title, heading, _old_body = base_elements()
        session, _ = open_session()
        session.builder.add_heading("1 New", level=1)
        session.builder.add_bullet_list(["first", "second"])
        new_heading = _paragraph(
            "1 New", start=heading["startIndex"], style="HEADING_1"
        )
        first = _paragraph("first", start=new_heading["endIndex"])
        second = _paragraph("second", start=first["endIndex"])
        tail = {
            "startIndex": second["endIndex"],
            "endIndex": second["endIndex"] + 1,
            "sectionBreak": {},
        }
        generated = [title, new_heading, first, second, tail]
        styles, table_fill = session.renderer.compile_formatting(generated, 1)
        self.assertFalse(table_fill)
        types = [next(iter(request)) for request in styles]
        self.assertIn("deleteParagraphBullets", types)
        create_indices = [
            index
            for index, kind in enumerate(types)
            if kind == "createParagraphBullets"
        ]
        self.assertTrue(create_indices)
        self.assertLess(types.index("deleteParagraphBullets"), min(create_indices))
        reset = styles[types.index("deleteParagraphBullets")][
            "deleteParagraphBullets"
        ]["range"]
        self.assertEqual(
            reset,
            {
                "startIndex": session.regen_start_index,
                "endIndex": tail["endIndex"] - 1,
            },
        )

    def test_compile_formatting_reset_includes_tab_id(self):
        elements, title, heading, _old_body = base_elements()
        pre = tabbed_payload(elements, revision="r1", tab_id="t1")
        with patch(
            "gwscli_wrapper.writing_docs.document_writer.run_gwscli_json",
            return_value=pre,
        ):
            session = writer.DocumentSession.open(
                "doc-1", tab_id="t1", timeout=30
            )
        session.builder.add_bullet_list(["item"])
        item = _paragraph("item", start=heading["startIndex"])
        tail = {
            "startIndex": item["endIndex"],
            "endIndex": item["endIndex"] + 1,
            "sectionBreak": {},
        }
        styles, _table_fill = session.renderer.compile_formatting(
            [title, item, tail], 1
        )
        reset_requests = [
            request for request in styles if "deleteParagraphBullets" in request
        ]
        self.assertEqual(len(reset_requests), 1)
        reset = reset_requests[0]["deleteParagraphBullets"]["range"]
        self.assertEqual(reset["tabId"], "t1")
        self.assertEqual(reset["startIndex"], session.regen_start_index)
        self.assertEqual(reset["endIndex"], tail["endIndex"] - 1)

    def test_table_fill_final_style_batch_reemits_reset_and_list_styles(self):
        elements, title, heading, _old_body = base_elements()
        session, _ = open_session()
        session.builder.add_heading("1 Data", level=1)
        session.builder.add_bullet_list(["item"])
        session.builder.add_table(["Name", "Value"], [["A", "1"]])
        marker = heading["startIndex"]
        para = _paragraph("1 Data", start=marker, style="HEADING_1")
        listed = _paragraph("item", start=para["endIndex"])
        listed["paragraph"]["bullet"] = {"listId": "kix.x", "nestingLevel": 0}
        table = _table_element(listed["endIndex"], [["", ""], ["", ""]])
        tail = {
            "startIndex": table["endIndex"],
            "endIndex": table["endIndex"] + 1,
            "sectionBreak": {},
        }
        after_structure = [title, para, listed, table, tail]
        calls = []

        def fake_run(arguments, **kwargs):
            calls.append(arguments)
            return run_result(payload_with(after_structure, "r5"))

        with patch(
            "gwscli_wrapper.writing_docs.document_writer.shutil.which",
            return_value="gwscli",
        ), patch(
            "gwscli_wrapper.writing_docs.document_writer.subprocess.run",
            side_effect=fake_run,
        ), patch(
            "gwscli_wrapper.writing_docs.document_writer._fetch_resource",
            side_effect=[
                payload_with(elements),
                payload_with(after_structure, "r2"),
                payload_with(after_structure, "r3"),
                payload_with(after_structure, "r4"),
            ],
        ):
            session.save()
        self.assertEqual(len(calls), 3)

        def batch(arguments):
            return [
                json.loads(arguments[index + 1])
                for index, token in enumerate(arguments)
                if token == "--requests"
            ]

        final_batch = batch(calls[-1])
        types = [next(iter(request)) for request in final_batch]
        self.assertIn("deleteParagraphBullets", types)
        self.assertIn("createParagraphBullets", types)
        self.assertLess(
            types.index("deleteParagraphBullets"),
            types.index("createParagraphBullets"),
        )
        self.assertNotIn(
            "deleteParagraphBullets",
            [next(iter(request)) for request in batch(calls[1])],
        )

    def test_empty_header_cell_produces_no_empty_text_style(self):
        session, _ = open_session()
        table = _table_element(1, [["", ""], ["a", "b"]])
        block = {
            "type": "table",
            "headers": ["", "H2"],
            "rows": [["a", "b"]],
        }
        table_fill = []
        table_styles = []
        session.renderer.tables.compile_fill(
            table,
            block,
            table_fill,
            table_styles,
            tab_id=None,
            usable_width_pt=451.28,
        )
        text_styles = [
            request["updateTextStyle"]["range"]
            for request in table_styles
            if "updateTextStyle" in request
        ]
        self.assertEqual(len(text_styles), 1)
        self.assertLess(text_styles[0]["startIndex"], text_styles[0]["endIndex"])

    def test_empty_headerless_cell_produces_no_bold_request(self):
        session, _ = open_session()
        table = _table_element(1, [["", ""]])
        block = {
            "type": "table",
            "headers": [],
            "rows": [["", "definition"]],
            "header_rows": 0,
            "first_column_text_style": TextStyle(bold=True),
        }
        table_fill = []
        table_styles = []
        session.renderer.tables.compile_fill(
            table,
            block,
            table_fill,
            table_styles,
            tab_id=None,
            usable_width_pt=451.28,
        )
        self.assertFalse(
            [request for request in table_styles if "updateTextStyle" in request]
        )

    def test_page_break_is_located_inside_its_paragraph(self):
        elements, title, heading, _old_body = base_elements()
        first = _paragraph("1 A", start=heading["startIndex"], style="HEADING_1")
        pb_start = first["endIndex"]
        page_break = {
            "startIndex": pb_start,
            "endIndex": pb_start + 2,
            "paragraph": {
                "paragraphStyle": {"namedStyleType": "NORMAL_TEXT"},
                "elements": [
                    {
                        "startIndex": pb_start,
                        "endIndex": pb_start + 1,
                        "pageBreak": {},
                    },
                    {
                        "startIndex": pb_start + 1,
                        "endIndex": pb_start + 2,
                        "textRun": {"content": "\n"},
                    },
                ],
            },
        }
        second = _paragraph("2 B", start=page_break["endIndex"], style="HEADING_1")
        tail = {
            "startIndex": second["endIndex"],
            "endIndex": second["endIndex"] + 1,
            "sectionBreak": {},
        }
        generated = [title, first, page_break, second, tail]
        session, _ = open_session()
        session.builder.add_heading("1 A", level=1)
        session.builder.add_page_break()
        session.builder.add_heading("2 B", level=1)
        styles, table_fill = session.renderer.compile_formatting(generated, 1)
        self.assertFalse(table_fill)
        self.assertTrue(styles)

    def test_missing_content_anchor_raises(self):
        elements, title, heading, _old_body = base_elements()
        after = [title, heading]
        session, _ = open_session()
        session.builder.add_heading("1 Expected", level=1)
        with self.assertRaisesRegex(GwscliError, "missing the paragraph"):
            session.renderer.compile_formatting(after, 1)


class ImageSizeResolverTests(unittest.TestCase):
    def test_default_dpi_converts_pixels_to_points(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "figure.png"
            _make_image(path, size=(96, 48))
            size = ImageSizeResolver().resolve(str(path))
        self.assertEqual(size.width_pt, 72.0)
        self.assertEqual(size.height_pt, 36.0)
        self.assertEqual(size.dpi, 96.0)

    def test_explicit_dpi_overrides_default(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "figure.png"
            _make_image(path, size=(96, 48))
            size = ImageSizeResolver().resolve(str(path), dpi=48)
        self.assertEqual(size.width_pt, 144.0)
        self.assertEqual(size.height_pt, 72.0)

    def test_max_width_clamps_while_preserving_aspect_ratio(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "figure.png"
            _make_image(path, size=(200, 100))
            size = ImageSizeResolver().resolve(str(path), max_width_pt=75)
        self.assertEqual(size.width_pt, 75.0)
        self.assertEqual(size.height_pt, 37.5)

    def test_unsupported_extension_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "figure.bmp"
            path.write_bytes(b"not-an-image")
            with self.assertRaisesRegex(GwscliError, "Unsupported"):
                ImageSizeResolver().resolve(str(path))

    def test_missing_file_rejected(self):
        with self.assertRaisesRegex(GwscliError, "not found"):
            ImageSizeResolver().resolve("/tmp/does-not-exist.png")


class ImageLoaderTests(unittest.TestCase):
    def test_builds_create_file_arguments(self):
        loader = ImageLoader(10, executable="gwscli")
        with patch(
            "gwscli_wrapper.building_docs.image_loader.run_gwscli_json",
            return_value={"id": "file-1"},
        ) as run:
            payload = loader.load("/tmp/figure.png", "Figure 1")
        self.assertEqual(payload, {"id": "file-1"})
        args = run.call_args.args[0]
        self.assertEqual(args[0:2], ["drive", "create_file"])
        self.assertEqual(args[args.index("--title") + 1], "Figure 1")
        self.assertEqual(args[args.index("--filePath") + 1], "/tmp/figure.png")
        self.assertEqual(args[args.index("--contentMimeType") + 1], "image/png")
        self.assertIn("--disableConversionToGoogleType", args)
        self.assertEqual(run.call_args.kwargs["operation"], "Drive upload")
        self.assertEqual(run.call_args.kwargs["timeout"], 10)
        self.assertEqual(run.call_args.kwargs["executable"], "gwscli")
        self.assertTrue(run.call_args.kwargs["confirm"])

    def test_jpeg_mime(self):
        loader = ImageLoader(10, executable="gwscli")
        with patch(
            "gwscli_wrapper.building_docs.image_loader.run_gwscli_json",
            return_value={"id": "file-1"},
        ) as run:
            loader.load("/tmp/figure.jpg", "Figure 1")
        args = run.call_args.args[0]
        self.assertEqual(args[args.index("--contentMimeType") + 1], "image/jpeg")

    def test_error_payload_rejected(self):
        loader = ImageLoader(10, executable="gwscli")
        with patch(
            "gwscli_wrapper.building_docs.image_loader.run_gwscli_json",
            return_value={"isError": True},
        ):
            with self.assertRaisesRegex(GwscliError, "reported an error"):
                loader.load("/tmp/figure.png", "Figure 1")

    def test_auth_failure_uses_guidance(self):
        loader = ImageLoader(10, executable="gwscli")
        with patch(
            "gwscli_wrapper.building_docs.image_loader.run_gwscli_json",
            side_effect=GwscliError("permission denied"),
        ):
            with self.assertRaisesRegex(GwscliError, "manually"):
                loader.load("/tmp/figure.png", "Figure 1")


class ImageIdResolverTests(unittest.TestCase):
    def test_extracts_id_shares_and_builds_url(self):
        resolver = ImageIdResolver(10, executable="gwscli")
        with patch(
            "gwscli_wrapper.building_docs.image_id_resolver.run_gwscli_json",
            return_value={"shareableLink": "ignored"},
        ) as run:
            uri = resolver.resolve({"id": "file-1"})
        self.assertEqual(
            uri, "https://drive.google.com/uc?export=download&id=file-1"
        )
        args = run.call_args.args[0]
        self.assertEqual(
            args,
            [
                "drive",
                "share_file",
                "--fileId",
                "file-1",
                "--permissionId",
                "anyoneWithLink",
                "--role",
                "reader",
            ],
        )
        self.assertTrue(run.call_args.kwargs["confirm"])

    def test_missing_id_rejected(self):
        with self.assertRaisesRegex(GwscliError, "file id"):
            ImageIdResolver(10).resolve({})

    def test_sharing_failure_propagates(self):
        resolver = ImageIdResolver(10, executable="gwscli")
        with patch(
            "gwscli_wrapper.building_docs.image_id_resolver.run_gwscli_json",
            side_effect=GwscliError("share failed"),
        ):
            with self.assertRaisesRegex(GwscliError, "share failed"):
                resolver.resolve({"id": "file-1"})


class _FakeSession:
    def __init__(self, usable_width_pt=400.0):
        self.blocks = []
        self.timeout = 5
        self.executable = "gwscli"
        self.usable_width_pt = usable_width_pt


class _StubSizeResolver:
    def __init__(self):
        self.calls = []

    def resolve(self, path, *, max_width_pt=None, dpi=None):
        self.calls.append((path, max_width_pt, dpi))
        return Size(width_pt=100.0, height_pt=50.0, dpi=96.0)


class _StubLoader:
    def __init__(self):
        self.calls = []

    def load(self, path, name):
        self.calls.append((path, name))
        return {"id": "file-1"}


class _StubIdResolver:
    def __init__(self):
        self.calls = []

    def resolve(self, payload):
        self.calls.append(payload)
        return "https://drive.google.com/uc?export=download&id=file-1"


class ImageBuilderTests(unittest.TestCase):
    def _builder(self, session):
        sizes = _StubSizeResolver()
        loader = _StubLoader()
        ids = _StubIdResolver()
        return ImageBuilder(
            session, size_resolver=sizes, loader=loader, id_resolver=ids
        ), sizes, loader, ids

    def test_builds_self_contained_block(self):
        session = _FakeSession()
        builder, sizes, loader, ids = self._builder(session)
        returned = builder.add_image("/tmp/figure.png", "Figure 1")
        self.assertIs(returned, session)
        block = session.blocks[0]
        self.assertEqual(block["type"], "image")
        self.assertEqual(block["uri"], "https://drive.google.com/uc?export=download&id=file-1")
        self.assertEqual(block["drive_file_id"], "file-1")
        self.assertEqual(block["width_pt"], 100.0)
        self.assertEqual(block["height_pt"], 50.0)
        self.assertEqual(block["alignment"], "CENTER")
        self.assertEqual(sizes.calls, [("/tmp/figure.png", 400.0, None)])
        self.assertEqual(loader.calls, [("/tmp/figure.png", "Figure 1")])
        self.assertEqual(ids.calls, [{"id": "file-1"}])

    def test_name_defaults_to_basename(self):
        session = _FakeSession()
        builder, _sizes, loader, _ids = self._builder(session)
        builder.add_image("/tmp/photo.png", None)
        self.assertEqual(loader.calls[0][1], "photo.png")

    def test_empty_name_rejected(self):
        builder, _sizes, _loader, _ids = self._builder(_FakeSession())
        with self.assertRaisesRegex(GwscliError, "name"):
            builder.add_image("/tmp/figure.png", "")

    def test_bad_alignment_rejected(self):
        builder, _sizes, _loader, _ids = self._builder(_FakeSession())
        with self.assertRaisesRegex(GwscliError, "alignment"):
            builder.add_image("/tmp/figure.png", "Figure 1", alignment="SIDEWAYS")

    def test_missing_file_rejected_before_upload(self):
        session = _FakeSession()
        builder = ImageBuilder(session)
        with self.assertRaisesRegex(GwscliError, "not found"):
            builder.add_image("/tmp/does-not-exist.png", "Figure 1")


class ImageRendererTests(unittest.TestCase):
    def test_request_includes_object_size(self):
        requests = ImageRenderer().structure_insert(
            _image_block(), {"index": 2603, "tabId": "t1"}
        )
        self.assertEqual(
            requests,
            [
                {
                    "insertInlineImage": {
                        "location": {"index": 2603, "tabId": "t1"},
                        "uri": "https://drive.google.com/uc?export=download&id=file-1",
                        "objectSize": {
                            "width": {"magnitude": 360.0, "unit": "PT"},
                            "height": {"magnitude": 202.5, "unit": "PT"},
                        },
                    }
                }
            ],
        )

    def test_missing_dimension_omits_object_size(self):
        block = _image_block(width_pt=None)
        requests = ImageRenderer().structure_insert(block, {"index": 1})
        self.assertNotIn("objectSize", requests[0]["insertInlineImage"])


class ImageRenderPipelineTests(unittest.TestCase):
    def test_skeleton_groups_flush_text_around_image(self):
        session, _ = open_session()
        session.blocks = [
            {"type": "heading", "text": "1 A", "level": 1},
            _image_block(),
            {"type": "figure_caption", "label": "Figure 1.", "description": "Cap"},
        ]
        groups = session.renderer._skeleton_groups()
        self.assertEqual([kind for kind, _ in groups], ["text", "image", "text"])
        self.assertEqual(groups[1][1]["type"], "image")

    def test_compile_insert_emits_inline_image(self):
        session, _ = open_session()
        session.blocks = [_image_block()]
        requests = session.renderer.compile_insert(5)
        self.assertEqual(len(requests), 2)
        self.assertIn("insertInlineImage", requests[0])
        self.assertEqual(
            requests[0]["insertInlineImage"]["uri"], _image_block()["uri"]
        )
        self.assertEqual(requests[1]["insertText"]["text"], "\n")
        self.assertEqual(
            requests[1]["insertText"]["location"]["index"], 6
        )

    def test_compile_formatting_aligns_image(self):
        session, _ = open_session()
        session.blocks = [_image_block()]
        title = _paragraph("Corporate title", start=1, style="TITLE")
        image = _image_paragraph(title["endIndex"])
        tail = {
            "startIndex": image["endIndex"],
            "endIndex": image["endIndex"] + 1,
            "sectionBreak": {},
        }
        styles, fills = session.renderer.compile_formatting([title, image, tail], 1)
        self.assertFalse(fills)
        alignments = [
            request["updateParagraphStyle"]["paragraphStyle"]["alignment"]
            for request in styles
            if "updateParagraphStyle" in request
        ]
        self.assertEqual(alignments, ["CENTER"])

    def test_compile_formatting_missing_image_raises(self):
        session, _ = open_session()
        session.blocks = [_image_block()]
        with self.assertRaisesRegex(GwscliError, "missing an inserted image"):
            session.renderer.compile_formatting(
                [_paragraph("Corporate title", start=1, style="TITLE")], 1
            )


class ImageVerificationTests(unittest.TestCase):
    def _final_payload(self, object_ids):
        title = _paragraph("Corporate title", start=1, style="TITLE")
        heading = _paragraph("1 Intro", start=title["endIndex"], style="HEADING_1")
        image = _image_paragraph(heading["endIndex"], "kix.1")
        tail = {
            "startIndex": image["endIndex"],
            "endIndex": image["endIndex"] + 1,
            "sectionBreak": {},
        }
        payload = payload_with([title, heading, image, tail], "r2")
        payload["content"]["inlineObjects"] = {
            object_id: {"objectId": object_id} for object_id in object_ids
        }
        return payload

    def test_images_ok_when_referenced_id_exists(self):
        session, _ = open_session()
        session.blocks = [_image_block()]
        with patch(
            "gwscli_wrapper.writing_docs._fetch_resource",
            return_value=self._final_payload(["kix.1"]),
        ):
            checks = session.verify()
        self.assertTrue(checks["images_ok"])

    def test_images_not_ok_when_id_unknown(self):
        session, _ = open_session()
        session.blocks = [_image_block()]
        with patch(
            "gwscli_wrapper.writing_docs._fetch_resource",
            return_value=self._final_payload(["kix.other"]),
        ):
            checks = session.verify()
        self.assertFalse(checks["images_ok"])


class HyperlinkBuilderBaseTests(unittest.TestCase):
    def test_build_run_validates(self):
        builder = HyperlinkBuilder()
        self.assertEqual(
            builder.build_run("label", "https://x"),
            {"text": "label", "url": "https://x"},
        )
        with self.assertRaisesRegex(GwscliError, "text"):
            builder.build_run("", "https://x")
        with self.assertRaisesRegex(GwscliError, "url"):
            builder.build_run("label", " ")

    def test_build_runs_normalizes_forms(self):
        builder = HyperlinkBuilder()
        runs = builder.build_runs(
            [
                "plain",
                {"text": "a", "url": "https://a"},
                ("b", "https://b"),
                {"text": "c", "url": None},
            ]
        )
        self.assertEqual(
            runs,
            [
                {"text": "plain", "url": None},
                {"text": "a", "url": "https://a"},
                {"text": "b", "url": "https://b"},
                {"text": "c", "url": None},
            ],
        )
        with self.assertRaisesRegex(GwscliError, "non-empty list"):
            builder.build_runs([])
        with self.assertRaisesRegex(GwscliError, "each hyperlink run"):
            builder.build_runs([123])


class HyperlinkBuilderMethodTests(unittest.TestCase):
    def setUp(self):
        self.session, _ = open_session()

    def test_add_hyperlink_builds_paragraph_block(self):
        self.session.builder.add_hyperlink("Docs", "https://docs.google.com")
        block = self.session.blocks[-1]
        self.assertEqual(block["type"], "hyperlink_paragraph")
        self.assertEqual(
            block["runs"],
            [{"text": "Docs", "url": "https://docs.google.com"}],
        )
        self.assertEqual(block["alignment"], "START")

    def test_add_linked_paragraph_mixes_plain_and_link_runs(self):
        self.session.builder.add_linked_paragraph(
            ["See ", {"text": "the guide", "url": "https://g"}, " now."]
        )
        block = self.session.blocks[-1]
        self.assertEqual(block["type"], "hyperlink_paragraph")
        self.assertEqual(
            [run["text"] for run in block["runs"]],
            ["See ", "the guide", " now."],
        )
        self.assertEqual(block["alignment"], "JUSTIFIED")

    def test_add_link_list_ordered_flag(self):
        self.session.builder.add_link_list(
            [["Ref - ", ("Hubstaff", "https://hub")]],
            ordered=True,
        )
        block = self.session.blocks[-1]
        self.assertEqual(block["type"], "hyperlink_list")
        self.assertTrue(block["ordered"])
        self.assertEqual(
            [run["url"] for run in block["items"][0]["runs"]],
            [None, "https://hub"],
        )

    def test_input_validation(self):
        with self.assertRaisesRegex(GwscliError, "alignment"):
            self.session.builder.add_hyperlink("x", "https://x", alignment="SIDEWAYS")
        with self.assertRaisesRegex(GwscliError, "url"):
            self.session.builder.add_hyperlink("x", "")
        with self.assertRaisesRegex(GwscliError, "non-empty list"):
            self.session.builder.add_link_list([])


class HyperlinkWriterBaseTests(unittest.TestCase):
    def test_compile_runs_range_and_tab(self):
        runs = [
            {"text": "See ", "url": None},
            {"text": "the", "url": "https://t"},
            {"text": " doc", "url": None},
        ]
        requests = HyperlinkWriter().compile_runs(runs, 10, 30, {"tabId": "t1"})
        self.assertEqual(len(requests), 1)
        style = requests[0]["updateTextStyle"]
        self.assertEqual(style["range"], {"startIndex": 14, "endIndex": 17, "tabId": "t1"})
        self.assertEqual(style["textStyle"], {"link": {"url": "https://t"}})
        self.assertEqual(style["fields"], "link")

    def test_compile_runs_uses_utf16_offsets(self):
        runs = [
            {"text": "Привет ", "url": None},
            {"text": "ссылка", "url": "https://c"},
        ]
        requests = HyperlinkWriter().compile_runs(runs, 1, 100, {})
        rng = requests[0]["updateTextStyle"]["range"]
        self.assertEqual(rng["startIndex"], 8)
        self.assertEqual(rng["endIndex"], 14)

    def test_plain_runs_emit_nothing(self):
        requests = HyperlinkWriter().compile_runs(
            [{"text": "plain", "url": None}], 1, 20, {}
        )
        self.assertEqual(requests, [])


class ParagraphHyperlinkWriterTests(unittest.TestCase):
    def test_compile_style_adds_link_and_paragraph_style(self):
        block = {
            "type": "hyperlink_paragraph",
            "runs": [{"text": "a", "url": "https://a"}],
            "alignment": "START",
        }
        requests = ParagraphWriter().compile_style(block, 5, 7, {})
        self.assertTrue(any("updateParagraphStyle" in req for req in requests))
        links = [
            req
            for req in requests
            if req.get("updateTextStyle", {}).get("fields") == "link"
        ]
        self.assertEqual(len(links), 1)
        self.assertEqual(
            links[0]["updateTextStyle"]["range"],
            {"startIndex": 5, "endIndex": 6},
        )

    def test_insert_hyperlink_ignores_plain_paragraph(self):
        self.assertEqual(
            ParagraphWriter().insert_hyperlink({"type": "paragraph"}, 1, 2, {}),
            [],
        )


class ListHyperlinkWriterTests(unittest.TestCase):
    def test_compile_styles_adds_bullets_and_link(self):
        block = {
            "type": "hyperlink_list",
            "ordered": True,
            "items": [
                {
                    "runs": [
                        {"text": "Ref - ", "url": None},
                        {"text": "Hub", "url": "https://h"},
                    ]
                }
            ],
        }
        requests = ListWriter().compile_styles(block, [(30, 42)], {})
        presets = [
            req["createParagraphBullets"]["bulletPreset"]
            for req in requests
            if "createParagraphBullets" in req
        ]
        self.assertEqual(presets, [NUMBERED_PRESET])
        links = [
            req
            for req in requests
            if req.get("updateTextStyle", {}).get("fields") == "link"
        ]
        self.assertEqual(len(links), 1)
        self.assertEqual(
            links[0]["updateTextStyle"]["range"],
            {"startIndex": 36, "endIndex": 39},
        )


class HyperlinkRenderPipelineTests(unittest.TestCase):
    def test_skeleton_groups_coalesce_hyperlink_text(self):
        session, _ = open_session()
        session.blocks = [
            {
                "type": "hyperlink_paragraph",
                "runs": [{"text": "L", "url": "https://l"}],
                "alignment": "START",
            },
            {
                "type": "hyperlink_list",
                "ordered": False,
                "items": [{"runs": [{"text": "a", "url": None}]}],
            },
        ]
        groups = session.renderer._skeleton_groups()
        self.assertEqual([kind for kind, _ in groups], ["text"])
        self.assertEqual(groups[0][1], "L\na\n")

    def test_compile_insert_emits_hyperlink_text(self):
        session, _ = open_session()
        session.blocks = [
            {
                "type": "hyperlink_paragraph",
                "runs": [{"text": "click", "url": "https://c"}],
                "alignment": "START",
            }
        ]
        requests = session.renderer.compile_insert(5)
        self.assertEqual(requests[0]["insertText"]["text"], "click\n")

    def test_compile_formatting_emits_link_request(self):
        session, _ = open_session()
        session.blocks = [
            {
                "type": "hyperlink_paragraph",
                "runs": [{"text": "click", "url": "https://c"}],
                "alignment": "START",
            }
        ]
        elements, title, heading, _old = base_elements()
        para = _paragraph("click", start=heading["startIndex"], style="NORMAL_TEXT")
        tail = {
            "startIndex": para["endIndex"],
            "endIndex": para["endIndex"] + 1,
            "sectionBreak": {},
        }
        styles, fills = session.renderer.compile_formatting([title, para, tail], 1)
        self.assertFalse(fills)
        links = [
            req
            for req in styles
            if req.get("updateTextStyle", {}).get("fields") == "link"
        ]
        self.assertEqual(len(links), 1)
        self.assertEqual(
            links[0]["updateTextStyle"]["textStyle"], {"link": {"url": "https://c"}}
        )

    def test_compile_formatting_hyperlink_list(self):
        session, _ = open_session()
        session.blocks = [
            {
                "type": "hyperlink_list",
                "ordered": True,
                "items": [
                    {
                        "runs": [
                            {"text": "Ref ", "url": None},
                            {"text": "L", "url": "https://l"},
                        ]
                    }
                ],
            }
        ]
        elements, title, heading, _old = base_elements()
        item = _paragraph(
            "Ref L", start=heading["startIndex"], style="NORMAL_TEXT"
        )
        tail = {
            "startIndex": item["endIndex"],
            "endIndex": item["endIndex"] + 1,
            "sectionBreak": {},
        }
        styles, _fills = session.renderer.compile_formatting([title, item, tail], 1)
        self.assertTrue(any("createParagraphBullets" in req for req in styles))
        links = [
            req
            for req in styles
            if req.get("updateTextStyle", {}).get("fields") == "link"
        ]
        self.assertEqual(len(links), 1)
        start = heading["startIndex"]
        rng = links[0]["updateTextStyle"]["range"]
        self.assertEqual(rng["startIndex"], start + len("Ref "))
        self.assertEqual(rng["endIndex"], start + len("Ref L"))


class HyperlinkVerificationTests(unittest.TestCase):
    def _final_payload(self, url):
        title = _paragraph("Corporate title", start=1, style="TITLE")
        heading = _paragraph("1 Intro", start=title["endIndex"], style="HEADING_1")
        para = _paragraph(
            "See the guide.", start=heading["endIndex"], style="NORMAL_TEXT"
        )
        para["paragraph"]["elements"][0]["textRun"]["textStyle"] = {
            "link": {"url": url}
        }
        tail = {
            "startIndex": para["endIndex"],
            "endIndex": para["endIndex"] + 1,
            "sectionBreak": {},
        }
        return payload_with([title, heading, para, tail], "r2")

    def test_links_ok_when_url_present(self):
        session, _ = open_session()
        session.blocks = [
            {
                "type": "hyperlink_paragraph",
                "runs": [{"text": "guide", "url": "https://g"}],
                "alignment": "START",
            }
        ]
        with patch(
            "gwscli_wrapper.writing_docs._fetch_resource",
            return_value=self._final_payload("https://g"),
        ):
            checks = session.verify()
        self.assertTrue(checks["links_ok"])

    def test_links_not_ok_when_url_absent(self):
        session, _ = open_session()
        session.blocks = [
            {
                "type": "hyperlink_paragraph",
                "runs": [{"text": "guide", "url": "https://g"}],
                "alignment": "START",
            }
        ]
        with patch(
            "gwscli_wrapper.writing_docs._fetch_resource",
            return_value=self._final_payload("https://other"),
        ):
            checks = session.verify()
        self.assertFalse(checks["links_ok"])

    def test_links_ok_when_no_hyperlinks(self):
        session, _ = open_session()
        session.blocks = [{"type": "paragraph", "text": "Body", "bold": False,
                           "italic": False, "alignment": "JUSTIFIED"}]
        with patch(
            "gwscli_wrapper.writing_docs._fetch_resource",
            return_value=self._final_payload("https://unused"),
        ):
            checks = session.verify()
        self.assertTrue(checks["links_ok"])


def tabbed_payload(
    elements,
    *,
    revision="r1",
    comments=None,
    comment_anchors=None,
    tab_id="t1",
):
    document_tab = {
        "body": {"content": copy.deepcopy(elements)},
        "documentStyle": {
            "pageSize": {
                "width": {"magnitude": 500, "unit": "PT"},
                "height": {"magnitude": 700, "unit": "PT"},
            },
            "marginLeft": {"magnitude": 50, "unit": "PT"},
            "marginRight": {"magnitude": 50, "unit": "PT"},
        },
    }
    if comment_anchors is not None:
        document_tab["commentAnchors"] = copy.deepcopy(comment_anchors)
    content = {
        "documentId": "doc-1",
        "revisionId": revision,
        "tabs": [
            {
                "tabProperties": {"tabId": tab_id, "title": "Main"},
                "documentTab": document_tab,
            }
        ],
    }
    if comments is not None:
        content["comments"] = copy.deepcopy(comments)
    return {"content": content}


def comment_anchor(anchor_id, start, end, tab_id="t1"):
    return {
        anchor_id: {
            "anchorId": anchor_id,
            "ranges": [
                {"startIndex": start, "endIndex": end, "tabId": tab_id}
            ],
        }
    }


def comment_thread(
    comment_id="comment-1",
    anchor_id="anchor-1",
    content="Please clarify.",
    author="Reviewer",
    status="OPEN",
    quote="Old generated text",
):
    return {
        "commentId": comment_id,
        "anchorId": anchor_id,
        "headPost": {
            "postId": comment_id,
            "content": content,
            "author": {"displayName": author},
            "createTime": "2026-12-19T12:22:09.022Z",
        },
        "status": status,
        "plainTextQuote": quote,
    }


class CommentAnchorPreservationTests(unittest.TestCase):
    def _open_tabbed(self, payload):
        with patch(
            "gwscli_wrapper.writing_docs.document_writer.run_gwscli_json",
            return_value=payload,
        ):
            return writer.DocumentSession.open("doc-1", tab_id="t1", timeout=30)

    def _build_new_body(self, session):
        session.builder.add_heading("1 New section", level=1)
        session.builder.add_paragraph("New body.")

    def _after_elements(self):
        elements, *_ = base_elements()
        return generated_elements(
            elements,
            ["1 New section", "New body."],
            styles=["HEADING_1", "NORMAL_TEXT"],
        )

    def _save_with_payloads(self, session, pre, after, final):
        with patch(
            "gwscli_wrapper.writing_docs.document_writer.shutil.which",
            return_value="gwscli",
        ), patch(
            "gwscli_wrapper.writing_docs.document_writer.subprocess.run",
            return_value=run_result(final),
        ), patch(
            "gwscli_wrapper.writing_docs.document_writer._fetch_resource",
            side_effect=[pre, after, final],
        ):
            return session.save()

    def _verify_with_final(self, session, final):
        with patch(
            "gwscli_wrapper.writing_docs._fetch_resource",
            return_value=final,
        ):
            return session.verify()

    def test_body_comment_orphaned_after_save(self):
        elements, _title, _heading, old_body = base_elements()
        comments = [
            comment_thread(
                content="Please clarify the value.",
                quote="Old generated text",
            )
        ]
        anchors = comment_anchor(
            "anchor-1", old_body["startIndex"], old_body["endIndex"]
        )
        pre = tabbed_payload(
            elements,
            revision="r1",
            comments=comments,
            comment_anchors=anchors,
        )
        after_elements = self._after_elements()
        tail = after_elements[-1]
        final_anchors = comment_anchor(
            "anchor-1", tail["startIndex"], tail["endIndex"]
        )
        after = tabbed_payload(
            after_elements,
            revision="r2",
            comments=comments,
            comment_anchors=final_anchors,
        )
        final = tabbed_payload(
            after_elements,
            revision="r3",
            comments=comments,
            comment_anchors=final_anchors,
        )
        session = self._open_tabbed(pre)
        self._build_new_body(session)

        result = self._save_with_payloads(session, pre, after, final)

        self.assertEqual(len(result["orphaned_comments"]), 1)
        orphaned = result["orphaned_comments"][0]
        self.assertEqual(orphaned["comment_id"], "comment-1")
        self.assertEqual(orphaned["author"], "Reviewer")
        self.assertEqual(orphaned["content"], "Please clarify the value.")
        self.assertEqual(orphaned["quote"], "Old generated text")
        self.assertEqual(orphaned["status"], "OPEN")
        self.assertEqual(orphaned["anchor_id"], "anchor-1")
        self.assertIn("comment_warning", result)
        self.assertIn("re-anchor", result["comment_warning"])
        with patch("builtins.print") as printed:
            checks = self._verify_with_final(session, final)
        printed.assert_called_once()
        self.assertIn("re-anchor", printed.call_args.args[0])
        self.assertFalse(checks["comments_anchored"])
        self.assertEqual(len(session.orphaned_comments), 1)

    def test_verifier_embeds_session_comment_tracker(self):
        elements, *_ = base_elements()
        session, _ = open_session(elements)
        verifier = DocumentVerifier(session)

        self.assertIsInstance(
            session.orphaned_comment_tracker, OrphanedCommentTracker
        )
        self.assertIs(
            verifier._orphaned_comment_tracker,
            session.orphaned_comment_tracker,
        )

    def test_body_comment_remains_anchored_after_save(self):
        elements, _title, _heading, old_body = base_elements()
        comments = [comment_thread()]
        anchors = comment_anchor(
            "anchor-1", old_body["startIndex"], old_body["endIndex"]
        )
        pre = tabbed_payload(
            elements,
            revision="r1",
            comments=comments,
            comment_anchors=anchors,
        )
        after_elements = self._after_elements()
        new_body = after_elements[2]
        final_anchors = comment_anchor(
            "anchor-1", new_body["startIndex"], new_body["endIndex"]
        )
        after = tabbed_payload(
            after_elements,
            revision="r2",
            comments=comments,
            comment_anchors=final_anchors,
        )
        final = tabbed_payload(
            after_elements,
            revision="r3",
            comments=comments,
            comment_anchors=final_anchors,
        )
        session = self._open_tabbed(pre)
        self._build_new_body(session)

        result = self._save_with_payloads(session, pre, after, final)

        self.assertEqual(result["orphaned_comments"], [])
        self.assertNotIn("comment_warning", result)
        with patch("builtins.print") as printed:
            checks = self._verify_with_final(session, final)
        printed.assert_not_called()
        self.assertTrue(checks["comments_anchored"])
        self.assertEqual(session.orphaned_comments, [])

    def test_no_comments_document_is_anchored(self):
        elements, *_ = base_elements()
        pre = tabbed_payload(elements, revision="r1")
        after_elements = self._after_elements()
        after = tabbed_payload(after_elements, revision="r2")
        final = tabbed_payload(after_elements, revision="r3")
        session = self._open_tabbed(pre)
        self._build_new_body(session)

        result = self._save_with_payloads(session, pre, after, final)

        self.assertEqual(result["orphaned_comments"], [])
        self.assertNotIn("comment_warning", result)
        with patch("builtins.print") as printed:
            checks = self._verify_with_final(session, final)
        printed.assert_not_called()
        self.assertTrue(checks["comments_anchored"])

    def test_front_matter_comment_before_marker_not_reported(self):
        elements, title, _heading, _old_body = base_elements()
        comments = [
            comment_thread(
                comment_id="comment-front",
                anchor_id="anchor-front",
                content="Title feedback.",
                quote="Corporate title",
            )
        ]
        anchors = comment_anchor(
            "anchor-front", title["startIndex"], title["endIndex"]
        )
        pre = tabbed_payload(
            elements,
            revision="r1",
            comments=comments,
            comment_anchors=anchors,
        )
        after_elements = self._after_elements()
        after = tabbed_payload(
            after_elements,
            revision="r2",
            comments=comments,
            comment_anchors={},
        )
        final = tabbed_payload(
            after_elements,
            revision="r3",
            comments=comments,
            comment_anchors={},
        )
        session = self._open_tabbed(pre)
        self._build_new_body(session)

        result = self._save_with_payloads(session, pre, after, final)

        self.assertEqual(session.tracked_comments, [])
        self.assertEqual(result["orphaned_comments"], [])
        self.assertNotIn("comment_warning", result)
        checks = self._verify_with_final(session, final)
        self.assertTrue(checks["comments_anchored"])

    def test_fetch_resource_adds_comments_flag(self):
        with patch(
            "gwscli_wrapper.writing_docs.document_writer.run_gwscli_json",
            return_value={"content": {}},
        ) as mocked:
            writer._fetch_resource(
                "doc-1", timeout=5, executable="/usr/bin/gwscli"
            )
            writer._fetch_resource(
                "doc-1",
                timeout=5,
                executable="/usr/bin/gwscli",
                include_comments=True,
            )
        plain_args = mocked.call_args_list[0].args[0]
        comments_args = mocked.call_args_list[1].args[0]
        self.assertNotIn("--commentsIncluded", plain_args)
        self.assertIn("--commentsIncluded", comments_args)


if __name__ == "__main__":
    unittest.main()
