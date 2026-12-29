"""Load and validate writer JSON input files.

Validation happens entirely offline before any Hubstaff request, so malformed
or unknown fields fail fast with no remote side effects. Omitted or ``null``
optional fields stay ``UNSET`` so update rendering can preserve current values.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

from .errors import ValidationError
from .models import UNSET, Task, TaskPatch

_CREATE_KEYS = {
    "subject",
    "project",
    "list",
    "description",
    "due_on",
    "due_at",
    "estimate_hours",
    "assignees",
    "labels",
    "followers",
}
_PATCH_KEYS = {
    "subject",
    "description",
    "due_on",
    "due_at",
    "estimate_hours",
    "assignees",
    "labels",
    "external_id",
}
_COMMENT_KEYS = {"content"}


def _load_object(path: str | Path) -> dict[str, Any]:
    """Read a UTF-8 JSON file and require an object at the root."""
    file_path = Path(path)
    try:
        text = file_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValidationError(
            f"Cannot read JSON file {file_path}: {exc}"
        ) from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValidationError(
            f"Invalid JSON in {file_path}: {exc.msg} at line {exc.lineno}"
        ) from exc
    if not isinstance(data, dict):
        raise ValidationError(f"JSON root in {file_path} must be an object")
    return data


def _reject_unknown(
    data: dict[str, Any], allowed: set[str], path: str | Path
) -> None:
    unknown = sorted(set(data) - allowed)
    if unknown:
        raise ValidationError(
            f"Unknown field(s) in {path}: {', '.join(unknown)}"
        )


def _require_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field} must be a non-empty string")
    return value


def _optional_text(value: Any, field: str) -> Any:
    if value is None or value is UNSET:
        return UNSET
    if not isinstance(value, str):
        raise ValidationError(f"{field} must be a string or null")
    return value


def _optional_required_text(value: Any, field: str) -> Any:
    if value is None or value is UNSET:
        return UNSET
    return _require_text(value, field)


def _optional_names(value: Any, field: str) -> Any:
    if value is None or value is UNSET:
        return UNSET
    if isinstance(value, str) or not isinstance(value, list):
        raise ValidationError(f"{field} must be a list of names or null")
    result: list[str] = []
    for index, item in enumerate(value):
        if not isinstance(item, str) or not item.strip():
            raise ValidationError(
                f"{field}[{index}] must be a non-empty string"
            )
        result.append(item)
    return tuple(result)


def _optional_estimate(value: Any, field: str) -> Any:
    if value is None or value is UNSET:
        return UNSET
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{field} must be a number or null")
    hours = float(value)
    if hours < 0:
        raise ValidationError(f"{field} must not be negative")
    return hours


def _parse_deadline(due_on: Any, due_at: Any) -> Any:
    """Parse ``due_on`` (date) or ``due_at`` (timezone-aware timestamp).

    v1 accepts only one deadline representation per payload, so supplying both
    is rejected rather than silently preferring one.
    """
    has_due_on = due_on is not None and due_on is not UNSET
    has_due_at = due_at is not None and due_at is not UNSET
    if has_due_on and has_due_at:
        raise ValidationError("Use either due_on or due_at, not both")
    if has_due_on:
        if not isinstance(due_on, str):
            raise ValidationError("due_on must be a date string or null")
        try:
            return dt.date.fromisoformat(due_on)
        except ValueError as exc:
            raise ValidationError(f"Invalid due_on date: {due_on!r}") from exc
    if has_due_at:
        if not isinstance(due_at, str):
            raise ValidationError("due_at must be a timestamp string or null")
        try:
            parsed = dt.datetime.fromisoformat(due_at.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValidationError(
                f"Invalid due_at timestamp: {due_at!r}"
            ) from exc
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValidationError("due_at must be timezone-aware")
        return parsed
    return UNSET


def _optional_external_id(value: Any) -> Any:
    if value is None or value is UNSET:
        return UNSET
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError("external_id must be an integer or null")
    return value


def load_task_create_json(path: str | Path) -> Task:
    """Load a create-task JSON file into a validated ``Task``."""
    data = _load_object(path)
    _reject_unknown(data, _CREATE_KEYS, path)
    if "subject" not in data:
        raise ValidationError("subject is required")
    if "project" not in data:
        raise ValidationError("project is required")
    if "list" not in data:
        raise ValidationError("list is required")
    subject = _require_text(data.get("subject"), "subject")
    project = _require_text(data.get("project"), "project")
    target_list = _require_text(data.get("list"), "list")
    return Task(
        subject=subject,
        description=_optional_text(data.get("description"), "description"),
        deadline=_parse_deadline(data.get("due_on"), data.get("due_at")),
        estimate_hours=_optional_estimate(
            data.get("estimate_hours"), "estimate_hours"
        ),
        project_name=project,
        list_name=target_list,
        assignees=_optional_names(data.get("assignees"), "assignees"),
        labels=_optional_names(data.get("labels"), "labels"),
        followers=_optional_names(data.get("followers"), "followers"),
    )


def load_task_patch_json(path: str | Path) -> TaskPatch:
    """Load an update-task JSON file into a validated ``TaskPatch``.

    ``followers`` is rejected explicitly because v1 task update has no
    ``follower_ids`` field and silently dropping it would hide the intent.
    """
    data = _load_object(path)
    if "followers" in data:
        raise ValidationError(
            "followers is not supported by v1 task update"
        )
    _reject_unknown(data, _PATCH_KEYS, path)
    return TaskPatch(
        subject=_optional_required_text(data.get("subject"), "subject"),
        description=_optional_text(data.get("description"), "description"),
        deadline=_parse_deadline(data.get("due_on"), data.get("due_at")),
        estimate_hours=_optional_estimate(
            data.get("estimate_hours"), "estimate_hours"
        ),
        assignees=_optional_names(data.get("assignees"), "assignees"),
        labels=_optional_names(data.get("labels"), "labels"),
        external_id=_optional_external_id(data.get("external_id")),
    )


def load_comment_json(path: str | Path) -> str:
    """Load a comment JSON file and return its plain-text content.

    ``attachments`` is rejected because v1 cannot upload comment attachments.
    """
    data = _load_object(path)
    if "attachments" in data:
        raise ValidationError(
            "Hubstaff Tasks API v1 does not support attaching files to comments"
        )
    _reject_unknown(data, _COMMENT_KEYS, path)
    if "content" not in data:
        raise ValidationError("content is required")
    content = data.get("content")
    if not isinstance(content, str) or not content.strip():
        raise ValidationError("content must be a non-empty string")
    return content
