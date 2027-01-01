"""Add missing project-memory Drive sources to one NotebookLM notebook.

Ambiguous add failures are re-listed before at most one retry because a blind
replay creates duplicate sources; added titles are re-read until they settle.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from ..domain.errors import (
    AuthenticationError,
    ExternalToolError,
    NotebookNotFoundError,
)
from ..domain.models import ExpectedSource, NotebookSource
from .nlm_client import NlmClient
from .source_registry import SourceRegistry

DEFAULT_TITLE_VERIFY_ATTEMPTS = 5
DEFAULT_TITLE_VERIFY_DELAY = 2.0


@dataclass(frozen=True)
class NewSourcesResult:
    """Outcome of adding missing expected sources to one notebook."""

    sources_added: int
    added_source_ids: tuple[str, ...]
    live_sources: tuple[NotebookSource, ...]
    errors: tuple[dict[str, object], ...]


class NewSourcesAdder:
    """Registers missing Drive sources and verifies their settled titles."""

    def __init__(
        self,
        nlm: NlmClient,
        *,
        title_verify_attempts: int = DEFAULT_TITLE_VERIFY_ATTEMPTS,
        title_verify_delay: float = DEFAULT_TITLE_VERIFY_DELAY,
        sleep: Callable[[float], None] | None = None,
    ) -> None:
        self._nlm = nlm
        self._title_verify_attempts = title_verify_attempts
        self._title_verify_delay = title_verify_delay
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
        if source.source_type in ("google_docs", "doc"):
            return "doc"
        return "pdf"

    def add_missing(
        self,
        notebook_id: str,
        expected: dict[str, ExpectedSource],
        existing: Sequence[NotebookSource],
    ) -> NewSourcesResult:
        """Add expected sources whose title is absent from the notebook."""
        errors: list[dict[str, object]] = []
        sources_added = 0
        added_source_ids: list[str] = []
        live_sources = list(existing)
        missing = SourceRegistry.find_missing(expected, existing)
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
                try:
                    live_sources = self._nlm.list_drive_sources(notebook_id)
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
        return NewSourcesResult(
            sources_added=sources_added,
            added_source_ids=tuple(added_source_ids),
            live_sources=tuple(live_sources),
            errors=tuple(errors),
        )

    def _verify_title(
        self,
        notebook_id: str,
        source_id: str,
        expected_title: str,
        fallback_sources: list[NotebookSource],
    ) -> tuple[bool, list[NotebookSource], ExternalToolError | None]:
        """Re-list notebook sources until the added source title settles."""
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
