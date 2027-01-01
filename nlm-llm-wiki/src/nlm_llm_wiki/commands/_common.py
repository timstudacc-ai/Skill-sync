"""Helpers shared by command operations: scan validation and report updates."""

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
from ..domain.models import DriveFile, LocalMemorySnapshot
from ..domain.naming import hash_map_path, validate_project_name
from ..notebooks.source_registry import SourceRegistry
from ..remote.errors import translate_drive_error
from ..remote.replicator import DriveAction


def validate_and_scan(
    context: OperationContext,
    local_path: Path,
    project_name: str,
) -> LocalMemorySnapshot:
    """Validate the project name, scan local memory, and account for it.

    Returns the snapshot while recording scan counts and skip warnings in the
    report. Skipped entries become warnings so users see why files were left
    out of replication. Running before any remote call keeps local errors
    from leaving partial remote state.
    """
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
    """Fold one replication outcome into the report.

    Created and updated actions bump their counters and mark the report
    changed; every other action is recorded as an item error with fallback
    code and message so no failure is silently dropped.
    """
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


def build_source_registry(
    context: OperationContext,
    snapshot: LocalMemorySnapshot,
    project_name: str,
) -> SourceRegistry:
    """Build the hash-aware source registry and record hash-state warnings."""
    registry = SourceRegistry(hash_map_path(snapshot.root), project_name)
    for warning in registry.warnings:
        context.report.add_warning(warning)
    return registry


def replicate_files(
    context: OperationContext,
    snapshot: LocalMemorySnapshot,
    project_folder: DriveFile,
    remote_files: dict[str, DriveFile],
    folder_cache: dict[str, str],
    registry: SourceRegistry,
    *,
    upload_paths: set[str],
) -> tuple[set[str], dict[str, str]]:
    """Replicate upload-eligible files and collect pending hashes.

    Files outside `upload_paths` are skipped so unchanged Drive files and
    NotebookLM sources are left untouched. Failed replications record their
    item error and add no pending hash.
    """
    changed_paths: set[str] = set()
    for local_file in snapshot.files:
        if local_file.relative_path not in upload_paths:
            continue
        action = context.replicator.replicate_one(
            local_file,
            project_folder,
            remote_files,
            folder_cache,
        )
        apply_drive_action(context.report, action)
        if action.action in ("created", "updated"):
            changed_paths.add(local_file.relative_path)
    pending_hashes = registry.pending_hashes(snapshot, changed_paths)
    return changed_paths, pending_hashes


def drive_call(
    operation: str,
    function: Any,
    *args: Any,
    **kwargs: Any,
) -> Any:
    """Run one gwscli-backed Drive call with layer error translation.

    Used where an operation calls the Drive client directly, such as folder
    creation during init when the repository's locate step is read-only.
    """
    try:
        return function(*args, **kwargs)
    except GwscliError as error:
        raise translate_drive_error(error, operation) from error
