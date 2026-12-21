"""Read-back verification (DocumentVerifier service)."""

from __future__ import annotations

import copy
from typing import TYPE_CHECKING, Any
from collections.abc import Mapping

from ..reading_docs import GwscliError
from ..writer_common import _caption_full_text, _paragraph_text

if TYPE_CHECKING:
    from ..writing_docs import DocumentSession


class DocumentVerifier:
    """Read-back checks for front matter plus generated formatting."""

    def __init__(self, session: DocumentSession) -> None:
        self._session = session

    def run(self) -> dict[str, bool]:
        from ..writing_docs import _fetch_resource, _resolve_regen_point, _resolve_tab_resource

        session = self._session
        if session.source_snapshot is None or session.regen_element_pos is None:
            raise GwscliError("document must be created with DocumentSession.open().")
        payload = _fetch_resource(
            session.document_id, timeout=session.timeout, executable=session.executable
        )
        if not isinstance(payload, Mapping) or not isinstance(
            payload.get("content"), Mapping
        ):
            raise GwscliError("Unexpected Docs response: missing object at 'content'.")
        current = payload["content"]
        checks: dict[str, bool] = {}
        checks["openable"] = True
        checks["same_document_id"] = True
        before_revision = session.source_snapshot.get("revisionId")
        after_revision = current.get("revisionId")
        checks["revision_advanced"] = isinstance(after_revision, str) and (
            not isinstance(before_revision, str) or after_revision != before_revision
        )
        try:
            before_front = self._front_elements(
                session.source_snapshot, session.front_element_count
            )
            after_front = self._front_elements(
                dict(current), session.front_element_count
            )
            checks["front_matter_intact"] = before_front == after_front
        except GwscliError:
            checks["front_matter_intact"] = False

        try:
            _tab_id, document_tab = _resolve_tab_resource(dict(current), session.tab_id)
            body_content = document_tab.get("body", {}).get("content", [])
            pos, _start = _resolve_regen_point(body_content, session.start_marker)
            checks["intro_section"] = True
            generated = body_content[pos:]
            inline_objects = document_tab.get("inlineObjects")
        except GwscliError:
            checks["intro_section"] = False
            generated = []
            inline_objects = None

        def _element_texts(element: Any) -> list[str]:
            if not isinstance(element, Mapping):
                return []
            if "paragraph" in element:
                return [_paragraph_text(element.get("paragraph"))]
            if "table" in element:
                table = element.get("table", {})
                texts: list[str] = []
                for row in table.get("tableRows", []) or []:
                    if not isinstance(row, Mapping):
                        continue
                    for cell in row.get("tableCells", []) or []:
                        if not isinstance(cell, Mapping):
                            continue
                        for item in cell.get("content", []) or []:
                            texts.extend(_element_texts(item))
                return texts
            return []

        generated_text = " ".join(
            text
            for element in generated
            for text in _element_texts(element)
            if isinstance(element, Mapping)
        )
        checks["has_tables"] = (
            any(
                isinstance(element, Mapping) and "table" in element for element in generated
            )
            if any(
                block.get("type") in ("table", "glossary_table") for block in session.blocks
            )
            else True
        )

        expected_levels = [
            block["level"] for block in session.blocks if block.get("type") == "heading"
        ]
        found_levels: list[int] = []
        for element in generated:
            if not isinstance(element, Mapping) or "paragraph" not in element:
                continue
            paragraph = element["paragraph"]
            style = (
                paragraph.get("paragraphStyle", {})
                if isinstance(paragraph, Mapping)
                else {}
            )
            named = style.get("namedStyleType") if isinstance(style, Mapping) else None
            if isinstance(named, str) and named.startswith("HEADING_"):
                try:
                    found_levels.append(int(named.split("_")[1]))
                except (IndexError, ValueError):
                    pass
        checks["headings_ok"] = (
            all(level in found_levels for level in expected_levels)
            if expected_levels
            else True
        )

        needs_bullets = any(block.get("type") == "bullet_list" for block in session.blocks)
        needs_numbered = any(
            block.get("type") == "numbered_list" for block in session.blocks
        )
        checks["lists_ok"] = True
        if needs_bullets or needs_numbered:
            bullet_paragraphs = [
                element
                for element in generated
                if isinstance(element, Mapping)
                and isinstance(element.get("paragraph"), Mapping)
                and "bullet" in element["paragraph"]
            ]
            checks["lists_ok"] = bool(bullet_paragraphs)

        needs_body = any(
            block.get("type") in ("paragraph", "bullet_list", "numbered_list")
            for block in session.blocks
        )
        if needs_body:
            checks["alignment_ok"] = any(
                isinstance(element, Mapping)
                and isinstance(element.get("paragraph"), Mapping)
                and isinstance(element["paragraph"].get("paragraphStyle"), Mapping)
                and element["paragraph"]["paragraphStyle"].get("alignment") == "JUSTIFIED"
                for element in generated
            )
        else:
            checks["alignment_ok"] = True

        needs_caption = any(
            block.get("type") in ("table_caption", "figure_caption")
            for block in session.blocks
        )
        if needs_caption:
            checks["captions_ok"] = all(
                _caption_full_text(block).split("—")[0].strip() in generated_text
                for block in session.blocks
                if block.get("type") in ("table_caption", "figure_caption")
            )
        else:
            checks["captions_ok"] = True

        table_blocks = [block for block in session.blocks if block.get("type") == "table"]
        if table_blocks:
            ok = True
            for block in table_blocks:
                for value in [
                    *block["headers"],
                    *[cell for row in block["rows"] for cell in row],
                ]:
                    if value and value not in generated_text:
                        ok = False
            checks["tables_ok"] = ok
        else:
            checks["tables_ok"] = True

        glossary_blocks = [
            block for block in session.blocks if block.get("type") == "glossary_table"
        ]
        if glossary_blocks:
            ok = True
            for block in glossary_blocks:
                for term, definition in block["entries"]:
                    if term and term not in generated_text:
                        ok = False
                    if definition and definition not in generated_text:
                        ok = False
            checks["glossary_ok"] = ok
        else:
            checks["glossary_ok"] = True

        needs_break = any(block.get("type") == "page_break" for block in session.blocks)
        if needs_break:
            checks["page_breaks_ok"] = any(
                "pageBreak" in str(element) or "sectionBreak" in str(element)
                for element in generated
            )
        else:
            checks["page_breaks_ok"] = True

        image_blocks = [
            block for block in session.blocks if block.get("type") == "image"
        ]
        if image_blocks:
            known_ids = set(inline_objects) if isinstance(inline_objects, Mapping) else set()
            found_ids: list[str] = []
            for element in generated:
                if not isinstance(element, Mapping):
                    continue
                paragraph = element.get("paragraph")
                if not isinstance(paragraph, Mapping):
                    continue
                for item in paragraph.get("elements", []) or []:
                    if not isinstance(item, Mapping):
                        continue
                    reference = item.get("inlineObjectElement")
                    if isinstance(reference, Mapping) and isinstance(
                        reference.get("inlineObjectId"), str
                    ):
                        found_ids.append(reference["inlineObjectId"])
            checks["images_ok"] = len(found_ids) == len(image_blocks) and all(
                object_id in known_ids for object_id in found_ids
            )
        else:
            checks["images_ok"] = True

        expected_urls: list[str] = []
        for block in session.blocks:
            kind = block.get("type")
            if kind == "hyperlink_paragraph":
                expected_urls.extend(
                    run["url"] for run in block["runs"] if run.get("url")
                )
            elif kind == "hyperlink_list":
                for item in block["items"]:
                    expected_urls.extend(
                        run["url"] for run in item["runs"] if run.get("url")
                    )
        if expected_urls:
            found_urls: set[str] = set()

            def _collect_link_urls(element: Any) -> None:
                if not isinstance(element, Mapping):
                    return
                paragraph = element.get("paragraph")
                if isinstance(paragraph, Mapping):
                    for item in paragraph.get("elements", []) or []:
                        if not isinstance(item, Mapping):
                            continue
                        run = item.get("textRun")
                        if not isinstance(run, Mapping):
                            continue
                        style = run.get("textStyle")
                        link = style.get("link") if isinstance(style, Mapping) else None
                        if isinstance(link, Mapping) and isinstance(
                            link.get("url"), str
                        ):
                            found_urls.add(link["url"])
                table = element.get("table")
                if isinstance(table, Mapping):
                    for row in table.get("tableRows", []) or []:
                        if not isinstance(row, Mapping):
                            continue
                        for cell in row.get("tableCells", []) or []:
                            if not isinstance(cell, Mapping):
                                continue
                            for nested in cell.get("content", []) or []:
                                _collect_link_urls(nested)

            for element in generated:
                _collect_link_urls(element)
            checks["links_ok"] = all(url in found_urls for url in expected_urls)
        else:
            checks["links_ok"] = True

        session.last_snapshot = copy.deepcopy(dict(current))
        return checks

    @staticmethod
    def _front_elements(snapshot: Mapping[str, Any], count: int) -> list[Any]:
        body = snapshot.get("tabs")
        elements: list[Any] | None = None
        if isinstance(body, list) and body:
            for tab in body:
                if not isinstance(tab, Mapping):
                    continue
                document_tab = tab.get("documentTab")
                if isinstance(document_tab, Mapping):
                    inner = document_tab.get("body", {})
                    if isinstance(inner, Mapping) and isinstance(
                        inner.get("content"), list
                    ):
                        elements = inner["content"]
                        break
        if elements is None:
            inner = snapshot.get("body", {})
            if isinstance(inner, Mapping):
                content = inner.get("content")
                if isinstance(content, list):
                    elements = content
        if elements is None:
            raise GwscliError("Verification snapshot is missing body content.")
        return elements[:count]


__all__ = [
    "DocumentVerifier",
]
