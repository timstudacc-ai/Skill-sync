"""Mapping-file schema, validation, and deterministic serialization.

The mapping document is the only persistent state the wrapper keeps in Drive.
It stores notebook IDs and metadata only; local paths and per-file IDs are
deliberately absent so the layer stays machine-agnostic.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone

from .errors import RemoteStateError

# Parsing requires exact equality, so an unknown version is rejected rather
# than interpreted with the wrong field contract.
SCHEMA_VERSION = 1


@dataclass(frozen=True)
class MappingDocument:
    """Parsed content of the per-project mapping JSON file.

    Note:
        The document never stores local paths, Drive file IDs, or NotebookLM
        source IDs because those values are machine- or run-specific.
    """

    schema_version: int
    project_name: str
    project_notebook_id: str
    documentation_notebook_ids: tuple[str, ...]
    updated_at: str | None = None


def _utc_timestamp(now: datetime | None = None) -> str:
    """Format `now` (or the current time) as UTC ISO 8601 with a `Z` suffix.

    A naive datetime is treated as UTC so callers can pass either aware or
    naive values without producing an offset other than `Z`.
    """
    moment = now if now is not None else datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return (
        moment.astimezone(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _validate_non_empty_string(value: object, field: str) -> str:
    """Reject a missing or blank mapping field with `mapping_invalid`."""
    if not isinstance(value, str) or not value.strip():
        raise RemoteStateError(
            f"Mapping field {field!r} must be a non-empty string.",
            code="mapping_invalid",
            details={"field": field},
        )
    return value


def parse_mapping(text: str, *, expected_project_name: str) -> MappingDocument:
    """Parse and validate a mapping file against the expected project.

    Args:
        text: Raw JSON content downloaded from the mapping file.
        expected_project_name: Project the command is operating on; a mapping
            for a different project is rejected so a name collision cannot
            rewire another project's notebooks.

    Returns:
        The validated mapping document with duplicated documentation IDs
        collapsed while preserving first-seen order.

    Raises:
        RemoteStateError: `mapping_invalid` for malformed JSON, wrong schema
            version, or wrong field types; `mapping_project_mismatch` when the
            stored project name differs from the requested one.

    Note:
        Unknown fields are ignored on read and dropped on write, so a newer
        writer's fields do not break an older reader. `bool` is rejected as
        `schema_version` explicitly because it is a subclass of `int`.
    """
    try:
        payload = json.loads(text)
    except (json.JSONDecodeError, TypeError) as error:
        raise RemoteStateError(
            "Mapping file is not valid JSON.",
            code="mapping_invalid",
        ) from error
    if not isinstance(payload, dict):
        raise RemoteStateError(
            "Mapping file must contain a JSON object.",
            code="mapping_invalid",
        )
    schema_version = payload.get("schema_version")
    if (
        isinstance(schema_version, bool)
        or not isinstance(schema_version, int)
        or schema_version != SCHEMA_VERSION
    ):
        raise RemoteStateError(
            f"Mapping schema_version must equal {SCHEMA_VERSION}.",
            code="mapping_invalid",
        )
    project_name = _validate_non_empty_string(
        payload.get("project_name"), "project_name"
    )
    if project_name != expected_project_name:
        raise RemoteStateError(
            "Mapping project_name does not match the requested project.",
            code="mapping_project_mismatch",
            details={"mapping_project_name": project_name},
        )
    project_notebook_id = _validate_non_empty_string(
        payload.get("project_notebook_id"), "project_notebook_id"
    )
    raw_documentation = payload.get("documentation_notebook_ids")
    if not isinstance(raw_documentation, list):
        raise RemoteStateError(
            "Mapping field 'documentation_notebook_ids' must be a list.",
            code="mapping_invalid",
        )
    documentation_ids: list[str] = []
    seen: set[str] = set()
    for entry in raw_documentation:
        identifier = _validate_non_empty_string(
            entry, "documentation_notebook_ids"
        )
        if identifier not in seen:
            seen.add(identifier)
            documentation_ids.append(identifier)
    updated_at = payload.get("updated_at")
    if updated_at is not None and not isinstance(updated_at, str):
        raise RemoteStateError(
            "Mapping field 'updated_at' must be a string when present.",
            code="mapping_invalid",
        )
    return MappingDocument(
        schema_version=SCHEMA_VERSION,
        project_name=project_name,
        project_notebook_id=project_notebook_id,
        documentation_notebook_ids=tuple(documentation_ids),
        updated_at=updated_at,
    )


def serialize_mapping(
    document: MappingDocument,
    *,
    now: datetime | None = None,
) -> str:
    """Serialize a mapping document to canonical JSON text.

    Args:
        document: Mapping content to write.
        now: Timestamp source for `updated_at`; defaults to current UTC time.

    Returns:
        Pretty-printed JSON with sorted keys, a sorted and deduplicated
        documentation notebook list, a fresh `updated_at`, and a trailing
        newline. Unknown fields are never carried through.
    """
    payload = {
        "schema_version": SCHEMA_VERSION,
        "project_name": document.project_name,
        "project_notebook_id": document.project_notebook_id,
        "documentation_notebook_ids": sorted(
            set(document.documentation_notebook_ids)
        ),
        "updated_at": _utc_timestamp(now),
    }
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"
