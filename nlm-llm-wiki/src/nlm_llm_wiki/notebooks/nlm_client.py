"""The wrapper's only adapter for the `nlm` CLI.

Owns subprocess invocation, JSON parsing, mutation pacing, and translation of
CLI failures into typed layer errors. It never starts a login flow and never
deletes notebooks or sources.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from collections.abc import Callable, Sequence
from typing import Any

from ..domain.errors import (
    AuthenticationError,
    ExternalToolError,
    NotebookNotFoundError,
)
from ..domain.models import (
    NotebookRef,
    NotebookSource,
    SourceAddOutcome,
    SyncReport,
)

# Bounds the `--source-ids` argument length and per-call request size.
DEFAULT_SYNC_CHUNK_SIZE = 20


class NlmClient:
    """Invoke `nlm` notebook and Drive-source commands for the wrapper.

    Args:
        executable: Explicit `nlm` path; resolved from PATH when omitted.
        timeout: Timeout for non-add commands.
        add_timeout: Timeout and `--wait-timeout` for source adds, which wait
            on NotebookLM processing and can take minutes per source.
        pacing_seconds: Minimum spacing between mutating calls, matching the
            CLI's rate guidance.
        sync_chunk_size: Maximum source IDs per sync invocation.
        clock: Monotonic clock source; injectable for deterministic tests.
        sleep: Sleep function; injectable for deterministic tests.

    Raises:
        ExternalToolError: `nlm_invalid_argument` for non-positive timeouts,
            negative pacing, or a non-positive chunk size.

    Note:
        Not thread-safe: mutation pacing shares one timestamp per client.
        Subprocess calls always use argument lists with `shell=False`,
        `NO_COLOR=1` for parseable text, and finite timeouts.
    """

    def __init__(
        self,
        *,
        executable: str | None = None,
        timeout: float = 60,
        add_timeout: float = 600,
        pacing_seconds: float = 2.0,
        sync_chunk_size: int = DEFAULT_SYNC_CHUNK_SIZE,
        clock: Callable[[], float] | None = None,
        sleep: Callable[[float], None] | None = None,
    ) -> None:
        if timeout <= 0:
            raise ExternalToolError(
                "nlm timeout must be greater than zero.",
                code="nlm_invalid_argument",
            )
        if add_timeout <= 0:
            raise ExternalToolError(
                "nlm add_timeout must be greater than zero.",
                code="nlm_invalid_argument",
            )
        if pacing_seconds < 0:
            raise ExternalToolError(
                "nlm pacing_seconds must be non-negative.",
                code="nlm_invalid_argument",
            )
        if (
            isinstance(sync_chunk_size, bool)
            or not isinstance(sync_chunk_size, int)
            or sync_chunk_size < 1
        ):
            raise ExternalToolError(
                "nlm sync_chunk_size must be a positive integer.",
                code="nlm_invalid_argument",
            )
        self._executable = executable
        self._timeout = timeout
        self._add_timeout = add_timeout
        self._pacing_seconds = pacing_seconds
        self._sync_chunk_size = sync_chunk_size
        self._clock = clock or time.monotonic
        self._sleep = sleep or time.sleep
        self._last_mutation_at: float | None = None

    def _cli(self) -> str:
        """Return the configured executable or the one found on PATH."""
        cli = self._executable or shutil.which("nlm")
        if not cli:
            raise ExternalToolError(
                "nlm was not found on PATH; install it before running this "
                "command.",
                code="nlm_not_found",
                details={"tool": "nlm"},
            )
        return cli

    def _run_process(
        self,
        arguments: list[str],
        *,
        operation: str,
        timeout: float,
    ) -> subprocess.CompletedProcess[str]:
        """Run one nlm command with a finite timeout and plain-text output.

        Returns the completed process even on a nonzero exit because callers
        classify failures from the combined output; timeout and launch errors
        raise `ExternalToolError`.
        """
        environment = dict(os.environ)
        environment["NO_COLOR"] = "1"
        try:
            return subprocess.run(
                arguments,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
                shell=False,
                env=environment,
            )
        except subprocess.TimeoutExpired as error:
            raise ExternalToolError(
                f"nlm {operation} timed out after {timeout:g} seconds.",
                code="nlm_timeout",
                details={"tool": "nlm", "operation": operation},
            ) from error
        except OSError as error:
            raise ExternalToolError(
                f"Unable to run nlm: {error}",
                code="nlm_error",
                details={"tool": "nlm", "operation": operation},
            ) from error

    def _raise_result_error(
        self,
        result: subprocess.CompletedProcess[str],
        operation: str,
        *,
        notebook_id: str | None = None,
        allow_not_found: bool = False,
    ) -> None:
        """Classify a failed nlm invocation into a typed layer error.

        Args:
            result: Completed process with nonzero exit code.
            operation: Command label used in messages and error details.
            notebook_id: Notebook ID for not-found reporting.
            allow_not_found: Map not-found wording to `NotebookNotFoundError`;
                only notebook-scoped calls enable it because other commands can
                mention "not found" for unrelated reasons.

        Note:
            Matching reads output text because the CLI exposes no stable error
            codes. Auth errors embed the manual `nlm login` instruction the
            user must run in their own terminal.
        """
        combined = (
            f"{result.stderr.strip()}\n{result.stdout.strip()}"
        ).strip()
        lowered = combined.lower()
        if allow_not_found and (
            "not_found" in lowered
            or "not found" in lowered
            or "does not exist" in lowered
        ):
            raise NotebookNotFoundError(
                f"Notebook {notebook_id!r} was not found.",
                code="notebook_not_found",
                details={"notebook_id": notebook_id},
            )
        auth_markers = (
            "authentication failed",
            "authentication expired",
            "expired credential",
            "credentials expired",
            "no stored credential",
            "unauthenticated",
            "unauthorized",
            "invalid_grant",
            "cookie",
            "not logged in",
            "login required",
        )
        if any(marker in lowered for marker in auth_markers):
            raise AuthenticationError(
                f"nlm {operation} failed because NotebookLM authentication is "
                "missing or expired. Run `nlm login` manually in your "
                "terminal, then rerun this command.",
                code="auth_expired",
                details={"tool": "nlm", "operation": operation},
            )
        raise ExternalToolError(
            f"nlm {operation} failed with exit code {result.returncode}"
            + (f": {combined}" if combined else "."),
            code="nlm_error",
            details={"tool": "nlm", "operation": operation},
        )

    @staticmethod
    def _parse_json(text: str, operation: str) -> Any:
        """Parse nlm JSON output, tolerating surrounding non-JSON noise.

        If the whole output is not valid JSON, the outermost object or array
        span is retried because the CLI can prepend or append banner text.
        Raises `ExternalToolError` with `nlm_malformed_response` when parsing
        still fails.
        """
        stripped = text.strip()
        try:
            return json.loads(stripped)
        except json.JSONDecodeError as error:
            candidates = [
                position
                for position in (stripped.find("{"), stripped.find("["))
                if position >= 0
            ]
            if candidates:
                start = min(candidates)
                end = max(stripped.rfind("}"), stripped.rfind("]"))
                if end > start:
                    try:
                        return json.loads(stripped[start : end + 1])
                    except json.JSONDecodeError:
                        pass
            raise ExternalToolError(
                f"nlm returned invalid JSON for {operation}.",
                code="nlm_malformed_response",
                details={"tool": "nlm", "operation": operation},
            ) from error

    def _run_json(
        self,
        arguments: list[str],
        *,
        operation: str,
        timeout: float,
        notebook_id: str | None = None,
        allow_not_found: bool = False,
    ) -> Any:
        """Run an nlm command, raise on failure, and return parsed JSON."""
        result = self._run_process(
            arguments, operation=operation, timeout=timeout
        )
        if result.returncode:
            self._raise_result_error(
                result,
                operation,
                notebook_id=notebook_id,
                allow_not_found=allow_not_found,
            )
        return self._parse_json(result.stdout, operation)

    def _pace(self) -> None:
        """Wait until the pacing interval has passed since the last mutation.

        Called only before mutating commands (source add and sync), which the
        CLI rate-limits.
        """
        now = self._clock()
        if self._last_mutation_at is not None:
            elapsed = now - self._last_mutation_at
            remaining = self._pacing_seconds - elapsed
            if remaining > 0:
                self._sleep(remaining)
        self._last_mutation_at = self._clock()

    def check_auth(self) -> None:
        """Verify NotebookLM credentials without starting a login flow.

        Raises `AuthenticationError` with the manual `nlm login` instruction
        when the check exits nonzero or reports an expired credential.
        """
        result = self._run_process(
            [self._cli(), "login", "--check"],
            operation="authentication check",
            timeout=self._timeout,
        )
        output = f"{result.stdout}\n{result.stderr}"
        lowered = output.lower()
        failure_markers = (
            "authentication failed",
            "authentication expired",
            "token expired",
            "expired credential",
            "credentials expired",
            "no stored credential",
            "not authenticated",
            "login required",
            "not logged in",
        )
        if result.returncode or any(
            marker in lowered for marker in failure_markers
        ):
            raise AuthenticationError(
                "NotebookLM authentication is missing or expired. Run "
                "`nlm login` manually in your terminal, then rerun this "
                "command.",
                code="auth_expired",
                details={"tool": "nlm"},
            )

    @staticmethod
    def _parse_notebook(
        payload: Any,
        *,
        fallback_id: str | None = None,
        fallback_title: str = "",
    ) -> NotebookRef:
        """Normalize an nlm notebook payload into a `NotebookRef`.

        Accepts both nested (`{"notebook": {...}}`) and flat payload shapes
        because list, get, and create responses differ. Fallback values cover
        fields the response omits. `source_count` rejects bools explicitly
        because bool is an int subclass.
        """
        if not isinstance(payload, dict):
            raise ExternalToolError(
                "nlm returned an invalid notebook object.",
                code="nlm_malformed_response",
                details={"tool": "nlm"},
            )
        if isinstance(payload.get("notebook"), dict):
            payload = payload["notebook"]
        notebook_id = (
            payload.get("notebook_id")
            or payload.get("id")
            or fallback_id
        )
        if not isinstance(notebook_id, str) or not notebook_id.strip():
            raise ExternalToolError(
                "nlm notebook response is missing notebook_id.",
                code="nlm_malformed_response",
                details={"tool": "nlm"},
            )
        title = payload.get("title")
        if not isinstance(title, str):
            title = fallback_title
        source_count = payload.get("source_count")
        if isinstance(source_count, bool) or not isinstance(source_count, int):
            try:
                source_count = int(source_count)
            except (TypeError, ValueError):
                source_count = 0
        url = payload.get("url")
        if not isinstance(url, str):
            url = ""
        return NotebookRef(
            notebook_id=notebook_id,
            title=title,
            source_count=source_count,
            url=url,
        )

    def list_notebooks(self) -> list[NotebookRef]:
        """List all notebooks in the active account.

        Accepts a bare list or an object with a `notebooks` list; any other
        shape raises `ExternalToolError` with `nlm_malformed_response`.
        """
        payload = self._run_json(
            [self._cli(), "notebook", "list", "--json"],
            operation="notebook list",
            timeout=self._timeout,
        )
        if isinstance(payload, dict):
            if isinstance(payload.get("notebooks"), list):
                entries = payload["notebooks"]
            else:
                raise ExternalToolError(
                    "nlm notebook list response must be a list.",
                    code="nlm_malformed_response",
                    details={"tool": "nlm"},
                )
        elif isinstance(payload, list):
            entries = payload
        else:
            raise ExternalToolError(
                "nlm notebook list response must be a list.",
                code="nlm_malformed_response",
                details={"tool": "nlm"},
            )
        return [self._parse_notebook(entry) for entry in entries]

    def get_notebook(self, notebook_id: str) -> NotebookRef:
        """Fetch one notebook by ID.

        Raises:
            ExternalToolError: `nlm_invalid_argument` for an empty ID.
            NotebookNotFoundError: When NotebookLM reports the ID missing.
        """
        if not isinstance(notebook_id, str) or not notebook_id.strip():
            raise ExternalToolError(
                "notebook_id must be a non-empty string.",
                code="nlm_invalid_argument",
            )
        payload = self._run_json(
            [
                self._cli(),
                "notebook",
                "get",
                notebook_id,
                "--json",
            ],
            operation="notebook get",
            timeout=self._timeout,
            notebook_id=notebook_id,
            allow_not_found=True,
        )
        return self._parse_notebook(payload, fallback_id=notebook_id)

    def create_notebook(self, title: str) -> NotebookRef:
        """Create a notebook with the given title and return its reference."""
        if not isinstance(title, str) or not title.strip():
            raise ExternalToolError(
                "title must be a non-empty string.",
                code="nlm_invalid_argument",
            )
        payload = self._run_json(
            [
                self._cli(),
                "notebook",
                "create",
                title,
                "--json",
            ],
            operation="notebook create",
            timeout=self._timeout,
        )
        return self._parse_notebook(payload, fallback_title=title)

    def list_drive_sources(self, notebook_id: str) -> list[NotebookSource]:
        """List the notebook's Drive-backed sources.

        Uses `--skip-freshness` because the wrapper forces sync explicitly by
        ID and does not consume freshness values. The listing exposes titles
        and types but no Drive file IDs, so titles become the matching key.
        """
        if not isinstance(notebook_id, str) or not notebook_id.strip():
            raise ExternalToolError(
                "notebook_id must be a non-empty string.",
                code="nlm_invalid_argument",
            )
        payload = self._run_json(
            [
                self._cli(),
                "source",
                "list",
                notebook_id,
                "--drive",
                "--skip-freshness",
                "--json",
            ],
            operation="source list",
            timeout=self._timeout,
            notebook_id=notebook_id,
            allow_not_found=True,
        )
        if isinstance(payload, dict):
            if isinstance(payload.get("sources"), list):
                entries = payload["sources"]
            elif isinstance(payload.get("drive_sources"), list):
                entries = payload["drive_sources"]
            else:
                raise ExternalToolError(
                    "nlm source list response must be a list.",
                    code="nlm_malformed_response",
                    details={"tool": "nlm"},
                )
        elif isinstance(payload, list):
            entries = payload
        else:
            raise ExternalToolError(
                "nlm source list response must be a list.",
                code="nlm_malformed_response",
                details={"tool": "nlm"},
            )
        sources: list[NotebookSource] = []
        for entry in entries:
            if not isinstance(entry, dict):
                raise ExternalToolError(
                    "nlm source list contains an invalid entry.",
                    code="nlm_malformed_response",
                    details={"tool": "nlm"},
                )
            source_id = entry.get("id") or entry.get("source_id")
            if not isinstance(source_id, str) or not source_id.strip():
                raise ExternalToolError(
                    "nlm source entry is missing a source id.",
                    code="nlm_malformed_response",
                    details={"tool": "nlm"},
                )
            title = entry.get("title")
            if not isinstance(title, str):
                title = ""
            source_type = entry.get("type") or entry.get("source_type")
            if not isinstance(source_type, str):
                source_type = ""
            sources.append(
                NotebookSource(
                    source_id=source_id,
                    title=title,
                    source_type=source_type,
                )
            )
        return sources

    def add_drive_source(
        self,
        notebook_id: str,
        drive_file_id: str,
        source_type: str,
        *,
        wait: bool = True,
    ) -> SourceAddOutcome:
        """Register a Drive file as a notebook source.

        Args:
            notebook_id: Target notebook ID.
            drive_file_id: Drive file to register.
            source_type: `doc` for native Google Docs or `pdf` for PDF blobs.
            wait: Wait for NotebookLM source processing with the configured
                add timeout; processing can take minutes per source.

        Returns:
            The created source's ID, title, and type; the title may briefly be
            `Untitled` while a slash-titled Doc settles.

        Raises:
            ExternalToolError: Invalid arguments, timeout, malformed response,
                or CLI failure.

        Note:
            Pacing is applied before this mutation. An ambiguous failure is
            not replayed here; the synchronizer reads back source titles first
            because adding the same Drive file twice creates a duplicate.
        """
        if not isinstance(notebook_id, str) or not notebook_id.strip():
            raise ExternalToolError(
                "notebook_id must be a non-empty string.",
                code="nlm_invalid_argument",
            )
        if not isinstance(drive_file_id, str) or not drive_file_id.strip():
            raise ExternalToolError(
                "drive_file_id must be a non-empty string.",
                code="nlm_invalid_argument",
            )
        if source_type not in ("doc", "pdf"):
            raise ExternalToolError(
                "source_type must be 'doc' or 'pdf'.",
                code="nlm_invalid_argument",
            )
        arguments = [
            self._cli(),
            "source",
            "add",
            notebook_id,
            "--drive",
            drive_file_id,
            "--type",
            source_type,
            "--json",
        ]
        if wait:
            timeout_value = (
                str(int(self._add_timeout))
                if float(self._add_timeout).is_integer()
                else str(self._add_timeout)
            )
            arguments.extend(
                ["--wait", "--wait-timeout", timeout_value]
            )
        self._pace()
        payload = self._run_json(
            arguments,
            operation="source add",
            timeout=self._add_timeout,
            notebook_id=notebook_id,
        )
        if not isinstance(payload, dict):
            raise ExternalToolError(
                "nlm source add response must be a JSON object.",
                code="nlm_malformed_response",
                details={"tool": "nlm"},
            )
        source_id = payload.get("source_id") or payload.get("id")
        if not isinstance(source_id, str) or not source_id.strip():
            raise ExternalToolError(
                "nlm source add response is missing source_id.",
                code="nlm_malformed_response",
                details={"tool": "nlm"},
            )
        title = payload.get("title")
        if not isinstance(title, str):
            title = ""
        returned_type = payload.get("source_type")
        if not isinstance(returned_type, str):
            returned_type = source_type
        return SourceAddOutcome(
            source_id=source_id,
            title=title,
            source_type=returned_type,
        )

    def sync_drive_sources(
        self,
        notebook_id: str,
        source_ids: Sequence[str],
    ) -> SyncReport:
        """Force-sync an explicit list of notebook source IDs.

        Args:
            notebook_id: Target notebook ID.
            source_ids: Source IDs to sync; an empty sequence returns a
                zero-count report without invoking the CLI.

        Returns:
            Requested and reported counts plus concatenated CLI output.

        Raises:
            ExternalToolError: Invalid arguments, CLI failure, or output
                without a parseable `Synced <N> source(s)` count.

        Note:
            Explicit IDs are required because `nlm source sync` without IDs
            selects only stale sources. A zero exit code is not treated as
            success proof: an unknown ID exits 0 while reporting `Synced 0`.
            IDs are split into chunks of the configured size.
        """
        if not isinstance(notebook_id, str) or not notebook_id.strip():
            raise ExternalToolError(
                "notebook_id must be a non-empty string.",
                code="nlm_invalid_argument",
            )
        identifiers = list(source_ids)
        for identifier in identifiers:
            if not isinstance(identifier, str) or not identifier.strip():
                raise ExternalToolError(
                    "source_ids must contain non-empty strings.",
                    code="nlm_invalid_argument",
                )
        if not identifiers:
            return SyncReport(
                requested_count=0,
                reported_synced_count=0,
                message="",
            )
        total_requested = 0
        total_reported = 0
        messages: list[str] = []
        for start in range(0, len(identifiers), self._sync_chunk_size):
            chunk = identifiers[start : start + self._sync_chunk_size]
            total_requested += len(chunk)
            self._pace()
            result = self._run_process(
                [
                    self._cli(),
                    "source",
                    "sync",
                    notebook_id,
                    "--source-ids",
                    ",".join(chunk),
                    "--confirm",
                ],
                operation="source sync",
                timeout=self._timeout,
            )
            if result.returncode:
                self._raise_result_error(
                    result,
                    "source sync",
                    notebook_id=notebook_id,
                    allow_not_found=True,
                )
            output = f"{result.stdout}\n{result.stderr}".strip()
            matches = re.findall(
                r"Synced\s+(\d+)\s+sources?(?:\(s\))?",
                output,
                re.IGNORECASE,
            )
            if not matches:
                raise ExternalToolError(
                    "Unable to parse synced source count from nlm source sync "
                    f"output: {output}",
                    code="nlm_sync_output_unparsed",
                    details={"tool": "nlm", "notebook_id": notebook_id},
                )
            total_reported += sum(int(value) for value in matches)
            if output:
                messages.append(output)
        return SyncReport(
            requested_count=total_requested,
            reported_synced_count=total_reported,
            message="\n".join(messages),
        )
