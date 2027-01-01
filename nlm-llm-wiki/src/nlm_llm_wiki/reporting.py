"""Mutable accumulator for the JSON report shared by every wrapper command."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from .domain.models import DanglingSource, OrphanFile, SkippedItem
from .notebooks.synchronizer import NotebookSyncResult

# Every report must carry all of these keys even when unused, so consumers can
# read a counter without checking for its presence.
COUNTER_NAMES = (
    "local_files_scanned",
    "markdown_files",
    "pdf_files",
    "skipped_files",
    "drive_files_created",
    "drive_files_updated",
    "sources_added",
    "sources_synced",
    "orphans_reported",
    "orphans_trashed",
    "dangling_sources",
)


class OperationReport:
    """Builds the single report envelope shared by all commands.

    Operations mutate the report only through its explicit methods so the
    output schema stays identical regardless of which operation produced it.
    """

    def __init__(self, operation: str, project_name: str) -> None:
        self._operation = operation
        self._project_name = project_name
        self._status = "ok"
        self._changed = False
        self._remote: dict[str, Any] = {
            "root_folder_id": None,
            "project_folder_id": None,
            "mapping_file_id": None,
            "project_notebook_id": None,
            "documentation_notebook_ids": [],
        }
        self._counts: dict[str, int] = {
            name: 0 for name in COUNTER_NAMES
        }
        self._notebooks: list[dict[str, Any]] = []
        self._skipped: list[SkippedItem] = []
        self._orphans: list[OrphanFile] = []
        self._dangling: list[DanglingSource] = []
        self._warnings: list[str] = []
        self._errors: list[dict[str, object]] = []

    def set_remote(
        self,
        *,
        root_folder_id: str | None = None,
        project_folder_id: str | None = None,
        mapping_file_id: str | None = None,
        project_notebook_id: str | None = None,
        documentation_notebook_ids: Sequence[str] = (),
    ) -> None:
        """Replace the remote-ID summary; unresolved fields stay null."""
        self._remote = {
            "root_folder_id": root_folder_id,
            "project_folder_id": project_folder_id,
            "mapping_file_id": mapping_file_id,
            "project_notebook_id": project_notebook_id,
            "documentation_notebook_ids": list(
                documentation_notebook_ids
            ),
        }

    def increment(self, counter: str, amount: int = 1) -> None:
        """Add to a known counter; unknown names are rejected to catch typos."""
        if counter not in self._counts:
            raise ValueError(f"Unknown report counter: {counter!r}")
        self._counts[counter] += amount

    def add_notebook_result(self, result: NotebookSyncResult) -> None:
        """Append a notebook entry and fold its errors and dangling sources in.

        Notebook errors are also copied to the top-level error list so a
        consumer can read every failure from one flat field.
        """
        entry_errors = []
        for error in result.errors:
            normalized = {
                "code": error.get("code", "item_error"),
                "message": error.get("message", ""),
                "path": error.get("path"),
                "notebook_id": error.get("notebook_id") or result.notebook_id,
            }
            entry_errors.append(normalized)
            self._errors.append(dict(normalized))
        self._notebooks.append(
            {
                "notebook_id": result.notebook_id,
                "title": getattr(result, "title", ""),
                "role": result.role,
                "sources_added": result.sources_added,
                "sources_synced": result.sources_synced,
                "errors": entry_errors,
            }
        )
        self.increment("sources_added", result.sources_added)
        self.increment("sources_synced", result.sources_synced)
        for dangling in result.dangling_sources:
            self.add_dangling(dangling)
        if self._errors:
            self._status = "partial"

    def add_skipped(self, item: SkippedItem) -> None:
        self._skipped.append(item)

    def add_orphan(self, orphan: OrphanFile) -> None:
        self._orphans.append(orphan)

    def add_dangling(self, dangling: DanglingSource) -> None:
        """Record a dangling source and bump its counter in step with the list."""
        self._dangling.append(dangling)
        self.increment("dangling_sources", 1)

    def add_warning(self, message: str) -> None:
        self._warnings.append(message)

    def add_error(
        self,
        *,
        code: str,
        message: str,
        path: str | None = None,
        notebook_id: str | None = None,
    ) -> None:
        """Record an item or notebook error and downgrade status to partial.

        An existing `error` status is preserved so a later item error cannot
        mask that the operation aborted.
        """
        self._errors.append(
            {
                "code": code,
                "message": message,
                "path": path,
                "notebook_id": notebook_id,
            }
        )
        if self._status == "ok":
            self._status = "partial"

    @property
    def has_errors(self) -> bool:
        return bool(self._errors)

    @property
    def status(self) -> str:
        return self._status

    @property
    def changed(self) -> bool:
        return self._changed

    def set_status(self, status: str) -> None:
        self._status = status

    def set_changed(self, changed: bool = True) -> None:
        self._changed = bool(changed)

    def to_dict(self) -> dict[str, object]:
        """Return a plain-dict snapshot of the envelope for JSON serialization.

        Lists and dicts are copied so report state cannot be mutated later
        through the returned structure.
        """
        return {
            "schema_version": 1,
            "operation": self._operation,
            "status": self._status,
            "project_name": self._project_name,
            "changed": self._changed,
            "remote": {
                "root_folder_id": self._remote["root_folder_id"],
                "project_folder_id": self._remote["project_folder_id"],
                "mapping_file_id": self._remote["mapping_file_id"],
                "project_notebook_id": self._remote["project_notebook_id"],
                "documentation_notebook_ids": list(
                    self._remote["documentation_notebook_ids"]
                ),
            },
            "counts": dict(self._counts),
            "notebooks": [dict(entry) for entry in self._notebooks],
            "skipped": [
                {
                    "path": item.relative_path,
                    "reason": item.reason,
                }
                for item in self._skipped
            ],
            "orphans": [
                {
                    "title": item.title,
                    "drive_file_id": item.drive_file_id,
                    "mime_type": item.mime_type,
                    "action": item.action,
                }
                for item in self._orphans
            ],
            "dangling_sources": [
                {
                    "notebook_id": item.notebook_id,
                    "source_id": item.source_id,
                    "title": item.title,
                }
                for item in self._dangling
            ],
            "warnings": list(self._warnings),
            "errors": [dict(error) for error in self._errors],
        }
