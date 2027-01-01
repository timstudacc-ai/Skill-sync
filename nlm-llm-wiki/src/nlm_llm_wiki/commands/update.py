"""Update an existing remote project memory layer and its mapped notebooks."""

from __future__ import annotations

from pathlib import Path

from ..context import OperationContext
from ..domain.errors import RemoteStateError
from ..domain.models import OrphanFile
from ..domain.naming import project_notebook_title
from ..notebooks.source_registry import SourceRegistry
from ..reporting import OperationReport
from ._common import build_source_registry, replicate_files, validate_and_scan


class UpdateOperation:
    """Refresh Drive files, handle orphans, and sync every mapped notebook."""

    def __init__(self, context: OperationContext) -> None:
        self._context = context

    def run(
        self,
        local_path: Path,
        project_name: str,
        *,
        prune: bool = False,
    ) -> OperationReport:
        """Update an existing layer and synchronize all mapped notebooks.

        Args:
            local_path: Project memory root containing the topic folders.
            project_name: Project folder name to locate in Drive.
            prune: Trash orphaned Drive files; when false they are reported
                with action `reported` and left untouched.

        Returns:
            Completed report; item and notebook failures are recorded rather
            than raised, and `changed` is true once the run proceeds.

        Raises:
            RemoteStateError: `layer_missing`, mapping errors, or duplicate
                remote entries.
            UsageError: Invalid project name.
            LocalInputError: Invalid local project memory root.
            AuthenticationError: Missing or expired credentials.

        Requires a complete layer and mapping; update never creates missing
        layer folders. Orphans are reported with action `reported` and left
        untouched unless `prune` is true, which trashes them and records a
        per-file item error on failure. The notebook order is project first,
        then documentation notebooks deduplicated by ID, so duplicate mapping
        entries do not trigger a double sync. A failing notebook is recorded
        and other notebooks still sync. Unchanged files are skipped via the
        local hash map; only stale and newly added sources are synced, and
        pending hashes are committed only when every notebook sync succeeds.
        `changed` becomes true once the run proceeds.
        """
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
        report.set_changed(True)
        folder_cache: dict[str, str] = {}
        _folders, remote_files = context.repository.scan_tree(
            state.project_folder.file_id, folder_cache
        )
        registry = build_source_registry(context, snapshot, project_name)
        upload_paths = registry.paths_needing_upload(snapshot, remote_files)
        changed_paths, pending_hashes = replicate_files(
            context,
            snapshot,
            state.project_folder,
            remote_files,
            folder_cache,
            registry,
            upload_paths=upload_paths,
        )
        orphans = sorted(
            (
                OrphanFile(
                    title=title,
                    drive_file_id=remote.file_id,
                    mime_type=remote.mime_type,
                    action="reported",
                )
                for title, remote in remote_files.items()
                if title not in snapshot.all_local_paths
            ),
            key=lambda item: item.title,
        )
        if prune:
            pruned_orphans = context.replicator.prune_orphans(
                orphans, confirm=True
            )
            for orphan in pruned_orphans:
                report.add_orphan(orphan)
                report.increment("orphans_reported", 1)
                if orphan.action == "trashed":
                    report.increment("orphans_trashed", 1)
                elif orphan.action == "failed":
                    report.add_error(
                        code="orphan_trash_failed",
                        message=orphan.error_message
                        or f"Failed to trash orphan {orphan.title}.",
                        path=orphan.title,
                    )
        else:
            for orphan in orphans:
                report.add_orphan(orphan)
                report.increment("orphans_reported", 1)
        expected = SourceRegistry.expected_sources(snapshot, remote_files)
        expected = registry.compute_stale_sources(
            expected, snapshot, only_paths=changed_paths
        )
        notebook_entries: list[tuple[str, str, str]] = [
            (
                mapping.project_notebook_id,
                "project",
                project_notebook_title(project_name),
            )
        ]
        seen_ids = {mapping.project_notebook_id}
        for documentation_id in mapping.documentation_notebook_ids:
            if documentation_id in seen_ids:
                continue
            seen_ids.add(documentation_id)
            notebook_entries.append(
                (documentation_id, "documentation", "")
            )
        notebooks_succeeded = True
        for notebook_id, role, title in notebook_entries:
            sync_result = context.synchronizer.synchronize(
                notebook_id,
                expected,
                role=role,
                add_missing=True,
                title=title,
            )
            report.add_notebook_result(sync_result)
            if sync_result.errors:
                notebooks_succeeded = False
        if notebooks_succeeded:
            registry.commit_hashes(pending_hashes)
        return report
