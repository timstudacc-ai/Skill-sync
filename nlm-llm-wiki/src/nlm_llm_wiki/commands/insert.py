"""Register a documentation notebook and sync project memory into it."""

from __future__ import annotations

from pathlib import Path

from ..context import OperationContext
from ..domain.errors import RemoteStateError, UsageError
from ..domain.mapping import MappingDocument
from ..domain.models import FileKind
from ..notebooks.source_registry import SourceRegistry
from ..reporting import OperationReport
from ._common import build_source_registry, validate_and_scan

DOCUMENT_MIME_TYPE = "application/vnd.google-apps.document"
PDF_MIME_TYPE = "application/pdf"


class InsertOperation:
    """Add a documentation notebook to the mapping and sync existing sources.

    Insert never creates Drive files, never commits local hashes, and never
    syncs the project notebook or other documentation notebooks. Repeating it
    with the same notebook ID is idempotent: the mapping stays unchanged and
    only stale or newly added sources are synced.
    """

    def __init__(self, context: OperationContext) -> None:
        self._context = context

    def run(
        self,
        local_path: Path,
        project_name: str,
        notebook_id: str,
    ) -> OperationReport:
        """Register the target notebook and synchronize project memory into it.

        Args:
            local_path: Project memory root containing the topic folders.
            project_name: Project folder name to locate in Drive.
            notebook_id: Existing documentation notebook ID to register; must
                not be the mapped project notebook.

        Returns:
            Completed report; `changed` reflects mapping, source additions,
            or recorded errors.

        Raises:
            UsageError: Empty or invalid notebook ID.
            RemoteStateError: `layer_missing`, mapping errors, missing target
                notebook, target equal to the project notebook, or duplicate
                remote entries.
            AuthenticationError: Missing or expired credentials.

        The target is verified to exist and rejected if it is the project
        notebook before the mapping is rewritten, so a typo never persists an
        unusable ID. The mapping is rewritten in place with the same file ID
        only when the ID is new. Supported local files missing from Drive or
        with a conflicting MIME type are item errors while sync continues with
        the files that are present. Stale expected sources are computed from
        the local hash map and synced with missing sources. `changed` is true
        when the mapping changed, errors were recorded, sources were added, or
        `sources_synced` is greater than zero.
        """
        if not isinstance(notebook_id, str) or not notebook_id.strip():
            raise UsageError(
                "notebook ID must be a non-empty string.",
                code="notebook_id_invalid",
            )
        context = self._context
        report = context.report
        snapshot = validate_and_scan(context, local_path, project_name)
        state = context.repository.locate(project_name)
        if state.root_folder is None or state.project_folder is None:
            raise RemoteStateError(
                f"Project memory layer for {project_name!r} does not exist in "
                "Google Drive. Run init first.",
                code="layer_missing",
                details={"project_name": project_name},
            )
        if state.mapping_file is None:
            raise RemoteStateError(
                f"Project memory layer for {project_name!r} is incomplete: "
                "the mapping file is missing.",
                code="layer_missing",
                details={"project_name": project_name},
            )
        mapping = context.repository.load_mapping(
            state.project_folder.file_id,
            project_name,
            required=True,
        )
        assert mapping is not None
        report.set_remote(
            root_folder_id=state.root_folder.file_id,
            project_folder_id=state.project_folder.file_id,
            mapping_file_id=state.mapping_file.file_id,
            project_notebook_id=mapping.project_notebook_id,
            documentation_notebook_ids=mapping.documentation_notebook_ids,
        )
        target_notebook = context.nlm.get_notebook(notebook_id)
        if notebook_id == mapping.project_notebook_id:
            raise RemoteStateError(
                "Insert targets a documentation notebook, not the project "
                "notebook.",
                code="target_is_project_notebook",
                details={"notebook_id": notebook_id},
            )
        documentation_ids = list(mapping.documentation_notebook_ids)
        mapping_changed = False
        if notebook_id not in documentation_ids:
            documentation_ids.append(notebook_id)
            document = MappingDocument(
                schema_version=1,
                project_name=project_name,
                project_notebook_id=mapping.project_notebook_id,
                documentation_notebook_ids=tuple(documentation_ids),
            )
            context.repository.replace_mapping(
                state.mapping_file.file_id, document
            )
            mapping_changed = True
        report.set_remote(
            root_folder_id=state.root_folder.file_id,
            project_folder_id=state.project_folder.file_id,
            mapping_file_id=state.mapping_file.file_id,
            project_notebook_id=mapping.project_notebook_id,
            documentation_notebook_ids=documentation_ids,
        )
        folder_cache: dict[str, str] = {}
        _folders, remote_files = context.repository.scan_tree(
            state.project_folder.file_id, folder_cache
        )
        for local_file in snapshot.files:
            remote = remote_files.get(local_file.relative_path)
            expected_mime = (
                DOCUMENT_MIME_TYPE
                if local_file.kind is FileKind.MARKDOWN
                else PDF_MIME_TYPE
            )
            if remote is None:
                report.add_error(
                    code="remote_file_missing",
                    message=(
                        f"Supported local file {local_file.relative_path} is "
                        "missing from Google Drive; insert does not create "
                        "Drive files."
                    ),
                    path=local_file.relative_path,
                )
            elif remote.mime_type != expected_mime:
                report.add_error(
                    code="remote_type_conflict",
                    message=(
                        f"Remote title {local_file.relative_path!r} has MIME "
                        f"type {remote.mime_type!r}, expected {expected_mime!r}."
                    ),
                    path=local_file.relative_path,
                )
        registry = build_source_registry(context, snapshot, project_name)
        expected = SourceRegistry.expected_sources(snapshot, remote_files)
        expected = registry.compute_stale_sources(expected, snapshot)
        sync_result = context.synchronizer.synchronize(
            notebook_id,
            expected,
            role="documentation",
            add_missing=True,
            title=target_notebook.title,
        )
        report.add_notebook_result(sync_result)
        report.set_changed(
            mapping_changed
            or report.has_errors
            or sync_result.sources_added > 0
            or sync_result.sources_synced > 0
        )
        return report
