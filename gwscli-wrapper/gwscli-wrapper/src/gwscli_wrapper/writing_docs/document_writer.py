"""Formatted in-place writer for existing Google Docs.

This module is independent from the read-only Markdown path in
``documents.py``. It targets an existing native Google Doc by ID and
regenerates everything from section 1 onward through
``gwscli docs update_doc`` batch requests.

Calling pattern::

    doc = DocumentSession.open(document_id)
    doc.builder.add_heading("1 Introduction", level=1)
    doc.builder.add_paragraph("Body text.")
    doc.save()
    doc.verify()

Most builder methods only append in-memory blocks. The one exception is
``add_image``, which uploads the file to Drive and shares it at authoring
time; the image block it appends already carries the resolved URI. Only
``save()`` performs the Docs delete/insert/format writes. No function in
this module invokes ``gwscli auth login``.
"""

from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import shutil
import subprocess
import sys
from collections.abc import Mapping, Sequence
from typing import Any

from ..building_docs.writer_builder import DocumentBuilder
from ..cli_runner import auth_guidance as _auth_guidance
from ..cli_runner import is_auth_message as _is_auth_message
from ..confirmation import ALLOW_ONCE_INPUT
from ..reading_docs.common import GwscliError, run_gwscli_json
from ..verification_docs.orphaned_comment_tracker import OrphanedCommentTracker
from ..verification_docs.writer_verifier import DocumentVerifier
from ..writer_common import _paragraph_text, _resolve_tab_resource


class DocumentSession:
    """In-memory session for one existing Google Doc."""

    def __init__(
        self,
        document_id: str,
        *,
        tab_id: str | None,
        start_marker: str | None,
        timeout: float,
        executable: str | None = None,
    ) -> None:
        from ..rendering_docs.writer_renderer import DocumentRenderer

        self.document_id = document_id
        self.tab_id = tab_id
        self.start_marker = start_marker
        self.timeout = timeout
        self.executable = executable
        self.revision_id: str | None = None
        self.source_snapshot: dict[str, Any] | None = None
        self.last_snapshot: dict[str, Any] | None = None
        self.regen_element_pos: int | None = None
        self.regen_start_index: int | None = None
        self.front_element_count: int = 0
        self.usable_width_pt: float | None = None
        self.blocks: list[dict[str, Any]] = []
        self.saved_revision_id: str | None = None
        self.orphaned_comment_tracker = OrphanedCommentTracker()
        self.renderer = DocumentRenderer(self)
        self.builder = DocumentBuilder(self)

    @property
    def tracked_comments(self) -> list[dict[str, Any]]:
        """Body-anchored comments recorded before the latest save."""
        return self.orphaned_comment_tracker.tracked_comments

    @property
    def orphaned_comments(self) -> list[dict[str, Any]]:
        """Tracked comments that lost their rendered anchor during the latest save."""
        return self.orphaned_comment_tracker.orphaned_comments

    def __repr__(self) -> str:
        return (
            f"DocumentSession(document_id={self.document_id!r}, "
            f"blocks={len(self.blocks)})"
        )

    @classmethod
    def open(
        cls,
        document_id: str,
        *,
        start_marker: str | None = None,
        tab_id: str | None = None,
        timeout: float = 30,
        executable: str | None = None,
    ) -> DocumentSession:
        """Open an existing Google Doc for formatted regeneration (read-only step)."""
        if not isinstance(document_id, str) or not document_id.strip():
            raise GwscliError("document_id must be a non-empty string.")
        if timeout <= 0:
            raise GwscliError("timeout must be greater than zero.")
        if start_marker is not None and (
            not isinstance(start_marker, str) or not start_marker.strip()
        ):
            raise GwscliError("start_marker must be a non-empty string when provided.")
        if tab_id is not None and (not isinstance(tab_id, str) or not tab_id.strip()):
            raise GwscliError("tab_id must be a non-empty string when provided.")

        payload = _fetch_resource(document_id, timeout=timeout, executable=executable)
        if isinstance(payload, Mapping) and payload.get("isError"):
            raise GwscliError(f"gwscli Docs read reported an error: {payload!r}.")
        if not isinstance(payload, Mapping) or not isinstance(
            payload.get("content"), Mapping
        ):
            raise GwscliError("Unexpected Docs response: missing object at 'content'.")
        resource = payload["content"]
        resolved_tab_id, document_tab = _resolve_tab_resource(resource, tab_id)
        body = document_tab.get("body")
        elements = body.get("content") if isinstance(body, Mapping) else None
        if not isinstance(elements, list) or not elements:
            raise GwscliError("Unexpected Docs response: body content is empty.")
        pos, start_index = _resolve_regen_point(elements, start_marker)

        session = cls(
            document_id,
            tab_id=resolved_tab_id,
            start_marker=start_marker,
            timeout=timeout,
            executable=executable,
        )
        revision = resource.get("revisionId")
        session.revision_id = revision if isinstance(revision, str) else None
        session.source_snapshot = copy.deepcopy(dict(resource))
        session.last_snapshot = copy.deepcopy(dict(resource))
        session.regen_element_pos = pos
        session.regen_start_index = start_index
        session.front_element_count = pos
        session.usable_width_pt = _usable_width(document_tab)
        return session

    def _refresh(
        self, *, resolve_marker: bool = True, include_comments: bool = False
    ) -> tuple[Mapping[str, Any], list[Any], int, int]:
        """Re-read the document and return ``(resource, elements, pos, start)``.

        ``resolve_marker=False`` reuses the saved regeneration point because
        after the delete the marker paragraph still exists at the same element
        position but its body indices have shifted.
        """
        payload = _fetch_resource(
            self.document_id,
            timeout=self.timeout,
            executable=self.executable,
            include_comments=include_comments,
        )
        if not isinstance(payload, Mapping) or not isinstance(
            payload.get("content"), Mapping
        ):
            raise GwscliError("Unexpected Docs response: missing object at 'content'.")
        resource = payload["content"]
        _tab_id, document_tab = _resolve_tab_resource(resource, self.tab_id)
        elements = document_tab.get("body", {}).get("content")
        if not isinstance(elements, list):
            raise GwscliError("Unexpected Docs response: body content is missing.")
        revision = resource.get("revisionId")
        self.revision_id = revision if isinstance(revision, str) else self.revision_id
        self.last_snapshot = copy.deepcopy(dict(resource))
        self.usable_width_pt = _usable_width(document_tab) or self.usable_width_pt
        if not resolve_marker:
            pos = self.regen_element_pos
            start = self.regen_start_index
            if pos is None or start is None:
                raise GwscliError(
                    "Regeneration point is unknown; open the document before saving."
                )
            return resource, elements, pos, start
        pos, start = _resolve_regen_point(elements, self.start_marker)
        self.regen_element_pos = pos
        self.regen_start_index = start
        return resource, elements, pos, start

    def save(self) -> dict[str, Any]:
        """Regenerate the document body from section 1 onward in place.

        Runs in stages because Docs update batches cannot be one transaction:
        delete+skeleton insert, optional table-fill, then style/formatting
        requests. Each stage re-reads the document and sends its own
        ``requiredRevisionId`` so a concurrent edit fails the batch instead of
        applying to shifted indices. A failure in a later stage is raised; the
        caller must inspect the live document rather than blindly retrying.

        Returns ``document_id``, ``revision_id``, ``orphaned_comments``, and an
        optional ``comment_warning``. Body-anchored reviewer comments are read
        before the delete and re-checked after the final format pass.
        """
        if not self.blocks:
            raise GwscliError("No report blocks were added; nothing to save.")

        resource, elements, pos, marker_index = self._refresh(
            include_comments=True
        )
        self.orphaned_comment_tracker.reset()
        self.orphaned_comment_tracker.track_before_regeneration(
            resource, self.tab_id, marker_index, elements
        )
        revision_id = _resource_revision(resource)
        delete_requests = self.renderer.compile_delete(elements, pos, marker_index)
        insert_requests = self.renderer.compile_insert(marker_index)
        _run_update(
            self,
            [*delete_requests, *insert_requests],
            operation="Docs update",
            revision_id=revision_id,
        )

        # Formatting targets are located by read-back content and indices, so
        # the document must be re-read after the skeleton changes it.
        resource_after_insert, elements_after_insert, pos_after_insert, _ = (
            self._refresh(resolve_marker=False, include_comments=True)
        )
        revision_after_insert = _resource_revision(resource_after_insert)
        style_requests, table_fill = self.renderer.compile_formatting(
            elements_after_insert, pos_after_insert
        )
        if table_fill:
            # Fill cells before styling so a re-read measures the final text.
            _run_update(
                self,
                table_fill,
                operation="Docs update",
                revision_id=revision_after_insert,
            )
            resource_after_fill, elements_after_fill, pos_after_fill, _ = (
                self._refresh(resolve_marker=False, include_comments=True)
            )
            revision_after_fill = _resource_revision(resource_after_fill)
            style_requests, _ = self.renderer.compile_formatting(
                elements_after_fill, pos_after_fill
            )
            _run_update(
                self,
                style_requests,
                operation="Docs update",
                revision_id=revision_after_fill,
            )
        else:
            _run_update(
                self,
                style_requests,
                operation="Docs update",
                revision_id=revision_after_insert,
            )

        final_payload = _fetch_resource(
            self.document_id,
            timeout=self.timeout,
            executable=self.executable,
            include_comments=True,
        )
        if isinstance(final_payload, Mapping) and isinstance(
            final_payload.get("content"), Mapping
        ):
            self.last_snapshot = copy.deepcopy(dict(final_payload["content"]))
            final_revision = final_payload["content"].get("revisionId")
            if isinstance(final_revision, str):
                self.saved_revision_id = final_revision
                self.revision_id = final_revision
            self.orphaned_comment_tracker.detect_orphaned(
                final_payload["content"], self.tab_id
            )
        result: dict[str, Any] = {
            "document_id": self.document_id,
            "revision_id": self.saved_revision_id,
            "orphaned_comments": self.orphaned_comments,
        }
        warning = self.orphaned_comment_tracker.warning_message()
        if warning is not None:
            result["comment_warning"] = warning
        return result

    def verify(self) -> dict[str, bool]:
        """Read the document back and return the verifier's check map."""
        return DocumentVerifier(self).run()


def _resource_revision(resource: Mapping[str, Any] | Any) -> str | None:
    """Extract a string ``revisionId`` for optimistic concurrency control."""
    revision = resource.get("revisionId") if isinstance(resource, Mapping) else None
    return revision if isinstance(revision, str) else None


def _top_level_text(element: Mapping[str, Any]) -> str:
    """Return the visible paragraph text of a top-level body element."""
    paragraph = element.get("paragraph")
    if not isinstance(paragraph, Mapping):
        return ""
    return _paragraph_text(paragraph)


def _resolve_regen_point(
    elements: list[Any],
    start_marker: str | None,
) -> tuple[int, int]:
    """Return ``(element_position, start_index)`` where regeneration begins.

    With ``start_marker``, the first top-level paragraph whose trimmed text
    starts with it wins. Without one, the first top-level HEADING_1 is used;
    failure is explicit rather than falling back to the document start.
    """
    if start_marker is not None:
        if not start_marker.strip():
            raise GwscliError("start_marker must be a non-empty string.")
        for pos, element in enumerate(elements):
            if not isinstance(element, Mapping) or "paragraph" not in element:
                continue
            text = _top_level_text(element).strip()
            if text.startswith(start_marker):
                start = element.get("startIndex")
                if not isinstance(start, int):
                    raise GwscliError(
                        "Document structure is missing startIndex; "
                        "cannot resolve regeneration point."
                    )
                return pos, start
        raise GwscliError(
            f"start_marker {start_marker!r} was not found in a top-level "
            "body paragraph."
        )
    for pos, element in enumerate(elements):
        if not isinstance(element, Mapping) or "paragraph" not in element:
            continue
        paragraph = element["paragraph"]
        style = (
            paragraph.get("paragraphStyle", {})
            if isinstance(paragraph, Mapping)
            else {}
        )
        named = style.get("namedStyleType") if isinstance(style, Mapping) else None
        if named == "HEADING_1":
            start = element.get("startIndex")
            if not isinstance(start, int):
                raise GwscliError(
                    "Document structure is missing startIndex; "
                    "cannot resolve regeneration point."
                )
            return pos, start
    raise GwscliError(
        "No top-level HEADING_1 paragraph found; pass start_marker explicitly."
    )


def _usable_width(document_tab: Mapping[str, Any]) -> float | None:
    """Return page width minus left/right margins in points, or ``None`` if unknown."""
    style = document_tab.get("documentStyle")
    if not isinstance(style, Mapping):
        return None
    try:
        page = style.get("pageSize", {}) or {}
        width = page.get("width", {}) or {}
        page_width = width.get("magnitude")
        margins = [
            (style.get(key, {}) or {}).get("magnitude")
            for key in ("marginLeft", "marginRight")
        ]
        if not isinstance(page_width, (int, float)):
            return None
        left, right = margins
        left = left if isinstance(left, (int, float)) else 0
        right = right if isinstance(right, (int, float)) else 0
        usable = float(page_width) - float(left) - float(right)
        return usable if usable > 0 else None
    except (TypeError, ValueError):
        return None


def _fetch_resource(
    document_id: str,
    *,
    timeout: float,
    executable: str | None,
    include_comments: bool = False,
) -> Any:
    """Read a document payload, replacing auth failures with manual guidance."""
    arguments = ["docs", "read_doc", "--documentId", document_id]
    if include_comments:
        arguments.append("--commentsIncluded")
    try:
        return run_gwscli_json(
            arguments,
            operation="Docs read",
            timeout=timeout,
            executable=executable,
        )
    except GwscliError as error:
        if _is_auth_message(str(error)):
            raise GwscliError(_auth_guidance("Docs read")) from error
        raise


def _run_update(
    session: DocumentSession,
    requests: list[dict[str, Any]],
    *,
    operation: str,
    revision_id: str | None,
) -> Any:
    """Send one ``docs update_doc`` batch, optionally pinned to a revision.

    Each request is passed as its own ``--requests`` argument, stdin receives
    the gwscli confirmation token, and auth-looking failures get guidance.
    Returns the decoded response; raises ``GwscliError`` on any failure.
    """
    if not requests:
        return None
    try:
        if session.timeout <= 0:
            raise GwscliError("timeout must be greater than zero.")
        cli = session.executable or shutil.which("gwscli")
        if not cli:
            raise GwscliError(
                "gwscli was not found on PATH; install it before writing."
            )
        arguments = [cli, "docs", "update_doc", "--documentId", session.document_id]
        for request in requests:
            arguments.extend(["--requests", json.dumps(request, ensure_ascii=False)])
        if revision_id:
            arguments.extend(
                ["--writeControl", json.dumps({"requiredRevisionId": revision_id})]
            )
        try:
            result = subprocess.run(
                arguments,
                input=ALLOW_ONCE_INPUT,
                capture_output=True,
                text=True,
                timeout=session.timeout,
                check=False,
                shell=False,
            )
        except subprocess.TimeoutExpired as error:
            raise GwscliError(
                f"gwscli {operation} timed out after {session.timeout:g} seconds."
            ) from error
        except OSError as error:
            raise GwscliError(f"Unable to run gwscli: {error}") from error
        if result.returncode:
            detail = result.stderr.strip()
            message = f"gwscli {operation} failed with exit code {result.returncode}"
            if detail:
                message += f": {detail}"
            if _is_auth_message(message):
                message += ". " + _auth_guidance(operation)
            raise GwscliError(message)
        try:
            payload = json.loads(result.stdout)
        except json.JSONDecodeError as error:
            raise GwscliError(
                f"gwscli returned invalid JSON for the {operation}."
            ) from error
        if isinstance(payload, Mapping) and payload.get("isError"):
            raise GwscliError(f"gwscli {operation} reported an error: {payload!r}.")
        return payload
    except GwscliError as error:
        if _is_auth_message(str(error)) and "manually" not in str(error):
            raise GwscliError(f"{error} {_auth_guidance(operation)}") from error
        raise


def _load_build_function(script_path: str) -> Any:
    """Import a report script by path and return its callable ``build(document)``."""
    from pathlib import Path as _Path

    path = _Path(script_path)
    if not path.is_file():
        raise GwscliError(f"Script file was not found: {script_path}.")
    module_name = "__gwscli_writer_script__"
    spec = importlib.util.spec_from_file_location(module_name, str(path))
    if spec is None or spec.loader is None:
        raise GwscliError(f"Unable to load script file: {script_path}.")
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception as error:
        raise GwscliError(f"Script file raised an error: {error}") from error
    build = getattr(module, "build", None)
    if not callable(build):
        raise GwscliError("Script file must expose a callable build(document).")
    return build


def main(argv: Sequence[str] | None = None) -> int:
    """Run the writer entry point: open, load script, build, save, verify.

    Returns 0 only when the save and every verification check succeed; write
    failures and failed checks print to stderr and return 1.
    """
    parser = argparse.ArgumentParser(prog="document_writer")
    parser.add_argument("--document-id", required=True)
    parser.add_argument("--script", required=True)
    parser.add_argument("--start-marker", default=None)
    parser.add_argument("--tab-id", default=None)
    parser.add_argument("--timeout", type=float, default=30)
    args = parser.parse_args(argv)

    try:
        document = DocumentSession.open(
            args.document_id,
            start_marker=args.start_marker,
            tab_id=args.tab_id,
            timeout=args.timeout,
        )
        build = _load_build_function(args.script)
        build(document)
        document.save()
        checks = document.verify()
    except GwscliError as error:
        print(str(error), file=sys.stderr)
        if _is_auth_message(str(error)):
            print(_auth_guidance("Docs update"), file=sys.stderr)
        return 1
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        print(
            "Verification failed for: " + ", ".join(sorted(failed)),
            file=sys.stderr,
        )
        return 1
    print(f"Document {args.document_id} updated and verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "DocumentSession",
    "main",
]
