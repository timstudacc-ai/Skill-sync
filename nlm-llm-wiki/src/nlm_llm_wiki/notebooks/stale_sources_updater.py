"""Force-sync explicit source IDs for stale and newly added sources."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ..domain.errors import (
    AuthenticationError,
    ExternalToolError,
    NotebookNotFoundError,
)
from ..domain.models import ExpectedSource, NotebookSource
from .nlm_client import NlmClient

DEFAULT_SYNC_CHUNK_SIZE = 20


@dataclass(frozen=True)
class StaleSourcesResult:
    """Outcome of syncing stale and newly added sources in one notebook."""

    sources_synced: int
    errors: tuple[dict[str, object], ...]


class StaleSourcesUpdater:
    """Synchronizes stale expected sources and newly added source IDs."""

    def __init__(
        self,
        nlm: NlmClient,
        *,
        sync_chunk_size: int = DEFAULT_SYNC_CHUNK_SIZE,
    ) -> None:
        self._nlm = nlm
        self._sync_chunk_size = sync_chunk_size

    @staticmethod
    def _error(
        code: str,
        message: str,
        *,
        notebook_id: str | None = None,
    ) -> dict[str, object]:
        return {
            "code": code,
            "message": message,
            "path": None,
            "notebook_id": notebook_id,
        }

    def update_sources(
        self,
        notebook_id: str,
        stale_sources: Sequence[ExpectedSource],
        existing: Sequence[NotebookSource],
        added_source_ids: Sequence[str] = (),
    ) -> StaleSourcesResult:
        """Sync stale sources matched by title and type plus added IDs."""
        expected_types = {
            source.title: source.source_type for source in stale_sources
        }
        source_ids = set(added_source_ids)
        for live_source in existing:
            expected_type = expected_types.get(live_source.title)
            if (
                expected_type is not None
                and live_source.source_type == expected_type
            ):
                source_ids.add(live_source.source_id)
        sorted_ids = sorted(source_ids)
        errors: list[dict[str, object]] = []
        total_requested = 0
        total_reported = 0
        for start in range(0, len(sorted_ids), self._sync_chunk_size):
            chunk = sorted_ids[start : start + self._sync_chunk_size]
            try:
                report = self._nlm.sync_drive_sources(notebook_id, chunk)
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
        if total_requested != total_reported:
            errors.append(
                self._error(
                    "source_sync_count_mismatch",
                    f"Requested sync of {total_requested} source(s), "
                    f"NotebookLM reported {total_reported}.",
                    notebook_id=notebook_id,
                )
            )
        return StaleSourcesResult(
            sources_synced=total_reported,
            errors=tuple(errors),
        )
