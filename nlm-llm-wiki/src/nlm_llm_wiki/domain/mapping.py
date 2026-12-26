from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone

from .errors import RemoteStateError

SCHEMA_VERSION = 1


@dataclass(frozen=True)
class MappingDocument:
    schema_version: int
    project_name: str
    project_notebook_id: str
    documentation_notebook_ids: tuple[str, ...]
    updated_at: str | None = None


def _utc_timestamp(now: datetime | None = None) -> str:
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
    if not isinstance(value, str) or not value.strip():
        raise RemoteStateError(
            f"Mapping field {field!r} must be a non-empty string.",
            code="mapping_invalid",
            details={"field": field},
        )
    return value


def parse_mapping(text: str, *, expected_project_name: str) -> MappingDocument:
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
