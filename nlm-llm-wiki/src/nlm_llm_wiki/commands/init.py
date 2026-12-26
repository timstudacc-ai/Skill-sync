from __future__ import annotations

from pathlib import Path

from ..context import OperationContext
from ..domain.errors import NotebookNotFoundError, RemoteStateError
from ..domain.mapping import MappingDocument
from ..domain.models import DriveFile, NotebookRef
from ..domain.naming import LAYER_ROOT_TITLE, project_notebook_title
from ..notebooks.source_registry import SourceRegistry
from ..reporting import OperationReport
from ._common import apply_drive_action, drive_call, validate_and_scan


class InitOperation:
    def __init__(self, context: OperationContext) -> None:
        self._context = context

    def _resolve_notebook(
        self,
        project_name: str,
        existing_mapping: MappingDocument | None,
    ) -> NotebookRef:
        context = self._context
        report = context.report
        if existing_mapping is not None:
            old_id = existing_mapping.project_notebook_id
            try:
                return context.nlm.get_notebook(old_id)
            except NotebookNotFoundError:
                created = context.nlm.create_notebook(
                    project_notebook_title(project_name)
                )
                report.add_warning(
                    f"Project notebook {old_id} was not found; created "
                    f"{created.notebook_id}."
                )
                return created
        refs = context.nlm.list_notebooks()
        expected_title = project_notebook_title(project_name)
        matches = [ref for ref in refs if ref.title == expected_title]
        if len(matches) > 1:
            raise RemoteStateError(
                f"Multiple NotebookLM notebooks use the title "
                f"{expected_title!r}.",
                code="notebook_ambiguous",
                details={"title": expected_title},
            )
        if len(matches) == 1:
            report.add_warning(
                f"Reused existing project notebook {matches[0].notebook_id} "
                f"with title {expected_title!r}."
            )
            return matches[0]
        return context.nlm.create_notebook(expected_title)

    def run(
        self,
        local_path: Path,
        project_name: str,
        *,
        override: bool = False,
    ) -> OperationReport:
        context = self._context
        report = context.report
        snapshot = validate_and_scan(context, local_path, project_name)
        state = context.repository.locate(
            project_name, create_root=False, create_project=False
        )
        existing_mapping: MappingDocument | None = None
        if state.project_folder is not None and state.mapping_file is not None:
            existing_mapping = context.repository.load_mapping(
                state.project_folder.file_id,
                project_name,
                required=True,
            )
            if not override:
                assert state.root_folder is not None
                assert state.mapping_file is not None
                assert existing_mapping is not None
                report.set_remote(
                    root_folder_id=state.root_folder.file_id,
                    project_folder_id=state.project_folder.file_id,
                    mapping_file_id=state.mapping_file.file_id,
                    project_notebook_id=existing_mapping.project_notebook_id,
                    documentation_notebook_ids=existing_mapping.documentation_notebook_ids,
                )
                return report
        elif state.project_folder is not None and state.mapping_file is None:
            if not override:
                raise RemoteStateError(
                    "Project memory layer is partial: the project folder "
                    "exists without a mapping file. Rerun init with --override "
                    "to repair it.",
                    code="layer_partial",
                    details={"project_name": project_name},
                )
        root_folder = state.root_folder
        if root_folder is None:
            root_folder = drive_call(
                "folder creation",
                context.drive.create_folder,
                LAYER_ROOT_TITLE,
                parent_id="root",
            )
        assert isinstance(root_folder, DriveFile)
        project_folder = state.project_folder
        if project_folder is None:
            project_folder = drive_call(
                "folder creation",
                context.drive.create_folder,
                project_name,
                parent_id=root_folder.file_id,
            )
        assert isinstance(project_folder, DriveFile)
        notebook = self._resolve_notebook(project_name, existing_mapping)
        documentation_ids = (
            existing_mapping.documentation_notebook_ids
            if existing_mapping is not None
            else ()
        )
        report.set_remote(
            root_folder_id=root_folder.file_id,
            project_folder_id=project_folder.file_id,
            mapping_file_id=(
                state.mapping_file.file_id
                if state.mapping_file is not None
                else None
            ),
            project_notebook_id=notebook.notebook_id,
            documentation_notebook_ids=documentation_ids,
        )
        folder_cache: dict[str, str] = {}
        _folders, remote_files = context.repository.scan_tree(
            project_folder.file_id, folder_cache
        )
        for local_file in snapshot.files:
            action = context.replicator.replicate_one(
                local_file,
                project_folder,
                remote_files,
                folder_cache,
            )
            apply_drive_action(report, action)
        expected = SourceRegistry.expected_sources(snapshot, remote_files)
        sync_result = context.synchronizer.synchronize(
            notebook.notebook_id,
            expected,
            role="project",
            add_missing=True,
            title=notebook.title,
        )
        report.add_notebook_result(sync_result)
        document = MappingDocument(
            schema_version=1,
            project_name=project_name,
            project_notebook_id=notebook.notebook_id,
            documentation_notebook_ids=documentation_ids,
        )
        if state.mapping_file is not None:
            context.repository.replace_mapping(
                state.mapping_file.file_id, document
            )
            mapping_id = state.mapping_file.file_id
        else:
            created_mapping = context.repository.create_mapping(
                project_folder.file_id, document
            )
            mapping_id = created_mapping.file_id
        report.set_remote(
            root_folder_id=root_folder.file_id,
            project_folder_id=project_folder.file_id,
            mapping_file_id=mapping_id,
            project_notebook_id=notebook.notebook_id,
            documentation_notebook_ids=documentation_ids,
        )
        report.set_changed(True)
        return report
