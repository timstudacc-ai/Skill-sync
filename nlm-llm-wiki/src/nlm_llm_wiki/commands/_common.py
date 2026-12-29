from __future__ import annotations

from pathlib import Path
from typing import Any

from gwscli_wrapper.reading_docs import GwscliError

from ..context import OperationContext
from ..domain.errors import (
    AuthenticationError,
    ExternalToolError,
    RemoteStateError,
)
from ..domain.models import LocalMemorySnapshot
from ..domain.naming import validate_project_name
from ..remote.errors import translate_drive_error
from ..remote.replicator import DriveAction


def validate_and_scan(
    context: OperationContext,
    local_path: Path,
    project_name: str,
) -> LocalMemorySnapshot:
    validate_project_name(project_name)
    snapshot = context.scanner.scan(local_path)
    report = context.report
    report.increment("local_files_scanned", len(snapshot.files))
    markdown_count = sum(
        1 for item in snapshot.files if item.kind.value == "markdown"
    )
    pdf_count = sum(
        1 for item in snapshot.files if item.kind.value == "pdf"
    )
    report.increment("markdown_files", markdown_count)
    report.increment("pdf_files", pdf_count)
    report.increment("skipped_files", len(snapshot.skipped))
    for item in snapshot.skipped:
        report.add_skipped(item)
        report.add_warning(
            f"Skipped {item.relative_path}: {item.reason}"
        )
    return snapshot


def apply_drive_action(report: Any, action: DriveAction) -> None:
    if action.action == "created":
        report.increment("drive_files_created", 1)
        report.set_changed(True)
        return
    if action.action == "updated":
        report.increment("drive_files_updated", 1)
        report.set_changed(True)
        return
    report.add_error(
        code=action.error_code or "drive_file_failed",
        message=action.error_message
        or f"Failed to replicate {action.relative_path}.",
        path=action.relative_path,
    )


def drive_call(
    operation: str,
    function: Any,
    *args: Any,
    **kwargs: Any,
) -> Any:
    try:
        return function(*args, **kwargs)
    except GwscliError as error:
        raise translate_drive_error(error, operation) from error
