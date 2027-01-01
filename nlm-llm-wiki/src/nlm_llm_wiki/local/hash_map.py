"""Local content-hash state used to skip unchanged Drive and NotebookLM work.

The state file is an optimization cache, not project truth: missing or
malformed state falls back to an empty map so the run performs a safe full
upload and source sync.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path

HASH_MAP_SCHEMA_VERSION = 1
HASH_CHUNK_SIZE = 1024 * 1024


def _utc_timestamp(now: datetime | None = None) -> str:
    """Format `now`, or the current UTC time, as ISO 8601 with a `Z` suffix."""
    moment = now if now is not None else datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return (
        moment.astimezone(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def sha256_file(path: Path, *, chunk_size: int = HASH_CHUNK_SIZE) -> str:
    """Return the SHA-256 hex digest of a file, read in chunks."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


class HashStore:
    """Reads and atomically writes the per-project local hash map."""

    def __init__(self, path: Path, project_name: str) -> None:
        self._path = Path(path)
        self._project_name = project_name

    @property
    def path(self) -> Path:
        return self._path

    def _validation_error(self, payload: object) -> str | None:
        if not isinstance(payload, dict):
            return "root must be a JSON object"
        version = payload.get("schema_version")
        if (
            isinstance(version, bool)
            or not isinstance(version, int)
            or version != HASH_MAP_SCHEMA_VERSION
        ):
            return f"schema_version must equal {HASH_MAP_SCHEMA_VERSION}"
        project_name = payload.get("project_name")
        if not isinstance(project_name, str) or not project_name.strip():
            return "project_name must be a non-empty string"
        if project_name != self._project_name:
            return "project_name does not match the requested project"
        files = payload.get("files")
        if not isinstance(files, dict):
            return "files must be an object"
        for key, value in files.items():
            if not isinstance(key, str) or not key.strip():
                return "file paths must be non-empty strings"
            if not isinstance(value, str) or not value.strip():
                return f"hash for {key!r} must be a non-empty string"
        return None

    def load(self) -> tuple[dict[str, str], str | None]:
        """Return stored hashes and an optional warning for missing or invalid state."""
        try:
            text = self._path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return {}, (
                f"Local hash map is missing at {self._path}; all files will be "
                "uploaded and sources resynced."
            )
        except OSError as error:
            return {}, (
                f"Local hash map at {self._path} could not be read ({error}); "
                "all files will be uploaded and sources resynced."
            )
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            return {}, (
                f"Local hash map at {self._path} is not valid JSON; rebuilding "
                "it from a full upload."
            )
        reason = self._validation_error(payload)
        if reason is not None:
            return {}, (
                f"Local hash map at {self._path} is malformed ({reason}); "
                "rebuilding it from a full upload."
            )
        return dict(payload["files"]), None

    def serialize(
        self,
        files: Mapping[str, str],
        *,
        now: datetime | None = None,
    ) -> str:
        """Serialize hashes to canonical JSON, dropping unknown fields."""
        payload = {
            "schema_version": HASH_MAP_SCHEMA_VERSION,
            "project_name": self._project_name,
            "files": dict(sorted(files.items())),
            "updated_at": _utc_timestamp(now),
        }
        return json.dumps(payload, indent=2, sort_keys=True) + "\n"

    def save(
        self,
        files: Mapping[str, str],
        *,
        now: datetime | None = None,
    ) -> None:
        """Write hashes via a temporary file in the state directory, then replace."""
        text = self.serialize(files, now=now)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=".hashes.",
            suffix=".tmp",
            dir=str(self._path.parent),
        )
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(text)
            os.replace(temporary_name, self._path)
        except BaseException:
            try:
                os.unlink(temporary_name)
            except OSError:
                pass
            raise
