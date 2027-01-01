"""Synchronize one NotebookLM notebook's project-memory Drive sources.

The sequence adds missing sources, verifies their titles, and force-syncs all
expected sources by explicit ID; notebook-level failures are recorded so other
notebooks in the same command can still synchronize.
"""

from __future__ import annotations

import time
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
    SyncReport,
)
from .nlm_client import NlmClient
from .source_registry import SourceRegistry

# Native Docs with slash-containing titles can briefly report as `Untitled`
# right after an add, so the title check retries a few times before failing.
DEFAULT_TITLE_VERIFY_ATTEMPTS = 5
DEFAULT_TITLE_VERIFY_DELAY = 2.0
# Bounds the `--source-ids` argument length and per-request source count.
DEFAULT_SYNC_CHUNK_SIZE = 20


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
    ) -> None:
        self._nlm = nlm
        self._title_verify_attempts = title_verify_attempts
        self._title_verify_delay = title_verify_delay
        self._sync_chunk_size = sync_chunk_size
        self._sleep = sleep or time.sleep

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

    def _add_type(self, source: ExpectedSource) -> str:
        """Map the listing source type to the `nlm source add --type` token."""
        if source.source_type in ("google_docs", "doc"):
            return "doc"
        return "pdf"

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
            expected: Expected sources keyed by relative-path title.
            role: `project` or `documentation`, copied into the result.
            add_missing: Register expected sources absent from the notebook;
                false restricts the run to syncing existing sources.
            title: Display title for the report entry when resolved.

        Returns:
            Per-notebook counts, conflicts, dangling sources, and errors.

        Raises:
            AuthenticationError: Propagates because an expired login cannot
                be fixed per notebook and remaining work would fail too.

        Note:
            Notebook-not-found and tool failures become recorded errors so
            other notebooks still synchronize. Every expected source is synced
            by explicit ID because `nlm source sync` without IDs selects only
            sources NotebookLM considers stale. An ambiguous add failure is
            re-listed before at most one retry because a blind replay creates
            duplicate sources. The returned count mismatch is recorded because
            exit code 0 alone does not prove sync.
        """
        errors: list[dict[str, object]] = []
        try:
            existing = self._nlm.list_drive_sources(notebook_id)
        except NotebookNotFoundError as error:
            errors.append(
                self._error(
                    error.code,
                    error.message,
                    notebook_id=notebook_id,
                )
            )
            return NotebookSyncResult(
                notebook_id=notebook_id,
                role=role,
                sources_added=0,
                sources_synced=0,
                conflicts=(),
                dangling_sources=(),
                errors=tuple(errors),
                title=title,
            )
        except AuthenticationError:
            raise
        except ExternalToolError as error:
            errors.append(
                self._error(
                    error.code,
                    error.message,
                    notebook_id=notebook_id,
                )
            )
            return NotebookSyncResult(
                notebook_id=notebook_id,
                role=role,
                sources_added=0,
                sources_synced=0,
                conflicts=(),
                dangling_sources=(),
                errors=tuple(errors),
                title=title,
            )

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

        missing = SourceRegistry.find_missing(expected, existing)
        sources_added = 0
        added_source_ids: list[str] = []
        live_sources = list(existing)

        if add_missing:
            for expected_source in missing:
                outcome_id: str | None = None
                added_this_run = False
                try:
                    outcome = self._nlm.add_drive_source(
                        notebook_id,
                        expected_source.drive_file_id,
                        self._add_type(expected_source),
                        wait=True,
                    )
                    outcome_id = outcome.source_id
                    added_this_run = True
                except AuthenticationError:
                    raise
                except NotebookNotFoundError as error:
                    errors.append(
                        self._error(
                            error.code,
                            error.message,
                            path=expected_source.title,
                            notebook_id=notebook_id,
                        )
                    )
                    continue
                except ExternalToolError as error:
                    # The add may have succeeded despite the error; read back
                    # before deciding whether a retry is safe.
                    try:
                        live_sources = self._nlm.list_drive_sources(
                            notebook_id
                        )
                    except AuthenticationError:
                        raise
                    except (NotebookNotFoundError, ExternalToolError) as read_error:
                        errors.append(
                            self._error(
                                error.code,
                                f"Source add failed and could not be verified: "
                                f"{error.message}; read-back failed: "
                                f"{read_error.message}",
                                path=expected_source.title,
                                notebook_id=notebook_id,
                            )
                        )
                        continue
                    found = next(
                        (
                            source
                            for source in live_sources
                            if source.title == expected_source.title
                        ),
                        None,
                    )
                    if found is not None:
                        outcome_id = found.source_id
                        added_this_run = True
                    else:
                        try:
                            outcome = self._nlm.add_drive_source(
                                notebook_id,
                                expected_source.drive_file_id,
                                self._add_type(expected_source),
                                wait=True,
                            )
                            outcome_id = outcome.source_id
                            added_this_run = True
                        except AuthenticationError:
                            raise
                        except NotebookNotFoundError as retry_error:
                            errors.append(
                                self._error(
                                    retry_error.code,
                                    retry_error.message,
                                    path=expected_source.title,
                                    notebook_id=notebook_id,
                                )
                            )
                            continue
                        except ExternalToolError as retry_error:
                            errors.append(
                                self._error(
                                    retry_error.code,
                                    f"Source add failed: {retry_error.message}",
                                    path=expected_source.title,
                                    notebook_id=notebook_id,
                                )
                            )
                            continue

                verified, live_sources, verify_error = self._verify_title(
                    notebook_id,
                    outcome_id or "",
                    expected_source.title,
                    live_sources,
                )
                if verify_error is not None:
                    errors.append(
                        self._error(
                            verify_error.code,
                            verify_error.message,
                            path=expected_source.title,
                            notebook_id=notebook_id,
                        )
                    )
                if not verified:
                    errors.append(
                        self._error(
                            "source_title_unverified",
                            f"Added source {outcome_id!r} did not settle to "
                            f"title {expected_source.title!r} after "
                            f"{self._title_verify_attempts} attempts.",
                            path=expected_source.title,
                            notebook_id=notebook_id,
                        )
                    )
                if outcome_id:
                    added_source_ids.append(outcome_id)
                if added_this_run:
                    sources_added += 1

        expected_titles = set(expected)
        source_ids = set(
            SourceRegistry.project_source_ids(live_sources, expected_titles)
        )
        source_ids.update(added_source_ids)
        sorted_ids = sorted(source_ids)

        total_requested = 0
        total_reported = 0
        sync_messages: list[str] = []
        for start in range(0, len(sorted_ids), self._sync_chunk_size):
            chunk = sorted_ids[start : start + self._sync_chunk_size]
            try:
                report: SyncReport = self._nlm.sync_drive_sources(
                    notebook_id, chunk
                )
            except AuthenticationError:
                raise
            except NotebookNotFoundError as error:
                errors.append(
                    self._error(
                        error.code,
                        error.message,
                        notebook_id=notebook_id,
                    )
                )
                break
            except ExternalToolError as error:
                errors.append(
                    self._error(
                        error.code,
                        error.message,
                        notebook_id=notebook_id,
                    )
                )
                break
            total_requested += report.requested_count
            total_reported += report.reported_synced_count
            if report.message:
                sync_messages.append(report.message)
        if total_requested != total_reported:
            errors.append(
                self._error(
                    "source_sync_count_mismatch",
                    f"Requested sync of {total_requested} source(s), "
                    f"NotebookLM reported {total_reported}.",
                    notebook_id=notebook_id,
                )
            )

        dangling_sources = tuple(
            DanglingSource(
                notebook_id=notebook_id,
                source_id=source.source_id,
                title=source.title,
            )
            for source in SourceRegistry.dangling_sources(
                live_sources, expected_titles
            )
        )
        return NotebookSyncResult(
            notebook_id=notebook_id,
            role=role,
            sources_added=sources_added,
            sources_synced=total_reported,
            conflicts=tuple(conflict_labels),
            dangling_sources=dangling_sources,
            errors=tuple(errors),
            title=title,
        )

    def _verify_title(
        self,
        notebook_id: str,
        source_id: str,
        expected_title: str,
        fallback_sources: list[NotebookSource],
    ) -> tuple[bool, list[NotebookSource], ExternalToolError | None]:
        """Re-list notebook sources until the added source title settles.

        Args:
            notebook_id: Notebook holding the added source.
            source_id: ID returned by the add call.
            expected_title: Relative-path title the source should report.
            fallback_sources: Source list to return if every listing fails.

        Returns:
            A tuple of the verification result, the latest source list (used
            by the caller for subsequent sync), and the last listing error if
            the final attempt failed.

        Note:
            The delay exists because slash-titled native Docs can briefly
            report `Untitled` right after being added.
        """
        latest = fallback_sources
        last_error: ExternalToolError | None = None
        for attempt in range(self._title_verify_attempts):
            try:
                latest = self._nlm.list_drive_sources(notebook_id)
            except AuthenticationError:
                raise
            except NotebookNotFoundError as error:
                last_error = error
            except ExternalToolError as error:
                last_error = error
            else:
                last_error = None
                if any(
                    (source.source_id == source_id and source.title == expected_title)
                    or source.title == expected_title
                    for source in latest
                ):
                    return True, latest, None
            if attempt < self._title_verify_attempts - 1:
                self._sleep(self._title_verify_delay)
        return False, latest, last_error
