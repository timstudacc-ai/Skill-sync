"""Synchronize one NotebookLM notebook's project-memory Drive sources.

The facade lists live sources once, reports conflicts and dangling sources,
delegates missing-source adds, and syncs only stale and newly added sources by
explicit ID. Notebook-level failures are recorded so other notebooks in the
same command can still synchronize.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from ..domain.errors import (
    AuthenticationError,
    ExternalToolError,
    NotebookNotFoundError,
)
from ..domain.models import (
    DanglingSource,
    ExpectedSource,
    NotebookSource,
)
from .new_sources_adder import (
    DEFAULT_TITLE_VERIFY_ATTEMPTS,
    DEFAULT_TITLE_VERIFY_DELAY,
    NewSourcesAdder,
    NewSourcesResult,
)
from .nlm_client import NlmClient
from .source_registry import SourceRegistry
from .stale_sources_updater import (
    DEFAULT_SYNC_CHUNK_SIZE,
    StaleSourcesResult,
    StaleSourcesUpdater,
)


@dataclass(frozen=True)
class NotebookSyncResult:
    """Per-notebook outcome folded into the command report.

    Errors from this notebook are stored both here and at the report top
    level; `conflicts` holds human-readable conflict labels.
    """

    notebook_id: str
    role: str
    sources_added: int
    sources_synced: int
    conflicts: tuple[str, ...]
    dangling_sources: tuple[DanglingSource, ...]
    errors: tuple[dict[str, object], ...]
    title: str = ""


class NotebookSynchronizer:
    """Synchronizes project-memory sources into one notebook at a time."""

    def __init__(
        self,
        nlm: NlmClient,
        *,
        title_verify_attempts: int = DEFAULT_TITLE_VERIFY_ATTEMPTS,
        title_verify_delay: float = DEFAULT_TITLE_VERIFY_DELAY,
        sync_chunk_size: int = DEFAULT_SYNC_CHUNK_SIZE,
        sleep: Callable[[float], None] | None = None,
        new_sources_adder: NewSourcesAdder | None = None,
        stale_sources_updater: StaleSourcesUpdater | None = None,
    ) -> None:
        self._nlm = nlm
        self._new_sources_adder = new_sources_adder or NewSourcesAdder(
            nlm,
            title_verify_attempts=title_verify_attempts,
            title_verify_delay=title_verify_delay,
            sleep=sleep,
        )
        self._stale_sources_updater = (
            stale_sources_updater
            or StaleSourcesUpdater(nlm, sync_chunk_size=sync_chunk_size)
        )

    @staticmethod
    def _error(
        code: str,
        message: str,
        *,
        path: str | None = None,
        notebook_id: str | None = None,
    ) -> dict[str, object]:
        return {
            "code": code,
            "message": message,
            "path": path,
            "notebook_id": notebook_id,
        }

    def _error_result(
        self,
        notebook_id: str,
        role: str,
        title: str,
        error: NotebookNotFoundError | ExternalToolError,
    ) -> NotebookSyncResult:
        return NotebookSyncResult(
            notebook_id=notebook_id,
            role=role,
            sources_added=0,
            sources_synced=0,
            conflicts=(),
            dangling_sources=(),
            errors=(
                self._error(
                    error.code,
                    error.message,
                    notebook_id=notebook_id,
                ),
            ),
            title=title,
        )

    def add_missing_sources(
        self,
        notebook_id: str,
        expected: dict[str, ExpectedSource],
        existing: list[NotebookSource],
    ) -> NewSourcesResult:
        """Delegate missing-source adds to the NewSourcesAdder collaborator."""
        return self._new_sources_adder.add_missing(
            notebook_id, expected, existing
        )

    def update_stale_sources(
        self,
        notebook_id: str,
        stale_sources: list[ExpectedSource],
        existing: list[NotebookSource],
        added_source_ids: tuple[str, ...] | list[str] = (),
    ) -> StaleSourcesResult:
        """Delegate stale and added source sync to the updater collaborator."""
        return self._stale_sources_updater.update_sources(
            notebook_id,
            stale_sources,
            existing,
            added_source_ids,
        )

    def synchronize(
        self,
        notebook_id: str,
        expected: dict[str, ExpectedSource],
        *,
        role: str,
        add_missing: bool = True,
        title: str = "",
    ) -> NotebookSyncResult:
        """Bring one notebook's project-memory sources to the expected state.

        Args:
            notebook_id: Target NotebookLM notebook ID.
            expected: Expected sources keyed by relative-path title; entries
                with `is_stale` true are force-synced.
            role: `project` or `documentation`, copied into the result.
            add_missing: Register expected sources absent from the notebook;
                false restricts the run to syncing stale existing sources.
            title: Display title for the report entry when resolved.

        Returns:
            Per-notebook counts, conflicts, dangling sources, and errors.

        Raises:
            AuthenticationError: Propagates because an expired login cannot
                be fixed per notebook and remaining work would fail too.

        Note:
            Notebook-not-found and tool failures become recorded errors so
            other notebooks still synchronize. Only stale sources and sources
            added this run are synced by explicit ID; unchanged sources are
            skipped because `nlm source sync` without IDs selects only sources
            NotebookLM considers stale. An ambiguous add failure is re-listed
            before at most one retry because a blind replay creates duplicate
            sources. The returned count mismatch is recorded because exit code
            0 alone does not prove sync.
        """
        try:
            existing = self._nlm.list_drive_sources(notebook_id)
        except AuthenticationError:
            raise
        except NotebookNotFoundError as error:
            return self._error_result(notebook_id, role, title, error)
        except ExternalToolError as error:
            return self._error_result(notebook_id, role, title, error)

        errors: list[dict[str, object]] = []
        conflicts = SourceRegistry.title_conflicts(expected, existing)
        conflict_labels: list[str] = []
        for expected_source, existing_source in conflicts:
            label = (
                f"{expected_source.title} "
                f"(expected {expected_source.source_type}, "
                f"found {existing_source.source_type})"
            )
            conflict_labels.append(label)
            errors.append(
                self._error(
                    "source_title_conflict",
                    f"Source title {expected_source.title!r} exists with type "
                    f"{existing_source.source_type!r}, expected "
                    f"{expected_source.source_type!r}; source was not added "
                    "again.",
                    path=expected_source.title,
                    notebook_id=notebook_id,
                )
            )

        if add_missing:
            add_result = self.add_missing_sources(
                notebook_id, expected, existing
            )
            sources_added = add_result.sources_added
            added_source_ids = add_result.added_source_ids
            live_sources = list(add_result.live_sources)
            errors.extend(add_result.errors)
        else:
            sources_added = 0
            added_source_ids = ()
            live_sources = list(existing)

        stale_sources = [
            source for source in expected.values() if source.is_stale
        ]
        sources_synced = 0
        if stale_sources or added_source_ids:
            stale_result = self.update_stale_sources(
                notebook_id,
                stale_sources,
                live_sources,
                added_source_ids,
            )
            sources_synced = stale_result.sources_synced
            errors.extend(stale_result.errors)

        dangling_sources = tuple(
            DanglingSource(
                notebook_id=notebook_id,
                source_id=source.source_id,
                title=source.title,
            )
            for source in SourceRegistry.dangling_sources(
                live_sources, set(expected)
            )
        )
        return NotebookSyncResult(
            notebook_id=notebook_id,
            role=role,
            sources_added=sources_added,
            sources_synced=sources_synced,
            conflicts=tuple(conflict_labels),
            dangling_sources=dangling_sources,
            errors=tuple(errors),
            title=title,
        )
