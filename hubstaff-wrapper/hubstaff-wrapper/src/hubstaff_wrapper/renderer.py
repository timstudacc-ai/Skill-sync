"""Render request models into Hubstaff Tasks v1 payload envelopes.

Rendering is pure and deterministic; names must already be resolved to IDs.
Updates compare against the freshly fetched current task and emit only changed
fields, since v1 has no lock version to protect against stale full-object PATCH.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from .errors import ValidationError
from .models import UNSET, Task, TaskPatch


def _require_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field} must be a non-empty string")
    return value


def _normalize_ids(value: Any, field: str) -> list[int] | None:
    if value is None:
        return None
    if isinstance(value, (str, bytes)) or not hasattr(value, "__iter__"):
        raise ValidationError(f"{field} must be a sequence of integer IDs or None")
    result: list[int] = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, int):
            raise ValidationError(f"{field} must contain integer IDs only")
        result.append(item)
    return result


def _normalize_hours(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError("estimate_hours must be a number or None")
    hours = float(value)
    if hours < 0:
        raise ValidationError("estimate_hours must not be negative")
    return hours


def _deadline_fields(value: Any) -> dict[str, Any]:
    """Convert a date or timezone-aware datetime into v1 due fields.

    Datetimes are normalized to UTC with a ``Z`` suffix so equivalent instants
    compare equal regardless of the caller's offset.
    """
    if value is None:
        return {"due_on": None, "due_at": None}
    if isinstance(value, dt.datetime):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValidationError("deadline datetime must be timezone-aware")
        utc_value = value.astimezone(dt.timezone.utc)
        return {"due_at": utc_value.isoformat().replace("+00:00", "Z"), "due_on": None}
    if isinstance(value, dt.date):
        return {"due_on": value.isoformat(), "due_at": None}
    raise ValidationError("deadline must be a date, timezone-aware datetime, or None")


def _parse_current_datetime(value: Any) -> dt.datetime | None:
    if not value or not isinstance(value, str):
        return None
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed


class TaskRenderer:
    """Produces v1 create/update/comment payloads from validated models."""

    def render_create(
        self,
        task: Task,
        *,
        assignee_ids: Any = UNSET,
        label_ids: Any = UNSET,
        follower_ids: Any = UNSET,
    ) -> dict[str, Any]:
        """Build ``{"task": ...}`` with only fields the caller supplied.

        ``None`` and ``UNSET`` optional fields are omitted rather than sent as
        null, matching v1's create behavior. Resume/ID fields must be passed
        pre-resolved so this function never performs name lookups.
        """
        if not isinstance(task, Task):
            raise ValidationError("task must be a Task instance")
        fields: dict[str, Any] = {"subject": _require_text(task.subject, "subject")}
        if task.description is not UNSET:
            if task.description is not None:
                if not isinstance(task.description, str):
                    raise ValidationError("description must be a string")
                fields["description"] = task.description
        if task.deadline is not UNSET and task.deadline is not None:
            deadline = _deadline_fields(task.deadline)
            if deadline["due_on"] is not None:
                fields["due_on"] = deadline["due_on"]
            else:
                fields["due_at"] = deadline["due_at"]
        if task.estimate_hours is not UNSET:
            hours = _normalize_hours(task.estimate_hours)
            if hours is not None:
                fields["estimate_hours"] = hours
        resolved_assignees = self._pick_ids(task.assignees, assignee_ids, "assignees")
        if resolved_assignees is not None:
            fields["assignee_ids"] = resolved_assignees
        resolved_labels = self._pick_ids(task.labels, label_ids, "labels")
        if resolved_labels is not None:
            fields["label_ids"] = resolved_labels
        resolved_followers = self._pick_ids(task.followers, follower_ids, "followers")
        if resolved_followers is not None:
            fields["follower_ids"] = resolved_followers
        return {"task": fields}

    def _pick_ids(self, raw_names: Any, resolved: Any, field: str) -> list[int] | None:
        """Return resolved IDs, or fail if unresolved names reached the renderer."""
        if resolved is not UNSET:
            return _normalize_ids(resolved, f"{field} IDs")
        if raw_names is UNSET or raw_names is None:
            return None
        raise ValidationError(f"{field} names must be resolved to IDs before rendering")

    def render_update(
        self,
        patch: TaskPatch,
        current_task: dict[str, Any],
        *,
        assignee_ids: Any = UNSET,
        label_ids: Any = UNSET,
    ) -> dict[str, Any]:
        """Build a minimal PATCH envelope containing only values that differ.

        List comparisons are order-insensitive because the API does not
        guarantee a stable order for assignee and label IDs. An unchanged patch
        yields ``{"task": {}}`` and callers skip the remote write.
        """
        if not isinstance(patch, TaskPatch):
            raise ValidationError("patch must be a TaskPatch instance")
        if not isinstance(current_task, dict):
            raise ValidationError("current_task must be the v1 task object")
        fields: dict[str, Any] = {}

        if patch.subject is not UNSET:
            subject = _require_text(patch.subject, "subject")
            if subject != current_task.get("subject"):
                fields["subject"] = subject

        if patch.description is not UNSET:
            new_value = patch.description
            if new_value is not None and not isinstance(new_value, str):
                raise ValidationError("description must be a string or None")
            current_value = current_task.get("description")
            if new_value != current_value:
                fields["description"] = new_value

        if patch.deadline is not UNSET:
            changes = self._deadline_changes(patch.deadline, current_task)
            fields.update(changes)

        if patch.estimate_hours is not UNSET:
            hours = _normalize_hours(patch.estimate_hours)
            current_hours = current_task.get("estimate_hours")
            if hours is None:
                if current_hours is not None:
                    fields["estimate_hours"] = None
            else:
                if current_hours is None or float(current_hours) != hours:
                    fields["estimate_hours"] = hours

        if patch.assignees is not UNSET:
            ids = self._update_ids(patch.assignees, assignee_ids, "assignees")
            if sorted(ids) != sorted(int(x) for x in current_task.get("assignee_ids") or []):
                fields["assignee_ids"] = ids

        if patch.labels is not UNSET:
            ids = self._update_ids(patch.labels, label_ids, "labels")
            if sorted(ids) != sorted(int(x) for x in current_task.get("label_ids") or []):
                fields["label_ids"] = ids

        if patch.followers is not UNSET:
            raise ValidationError("v1 task update does not support follower_ids")

        if patch.external_id is not UNSET:
            if patch.external_id is not None:
                if isinstance(patch.external_id, bool) or not isinstance(
                    patch.external_id, int
                ):
                    raise ValidationError("external_id must be an integer or None")
            fields["external_id"] = patch.external_id

        return {"task": fields}

    def _update_ids(self, raw_names: Any, resolved: Any, field: str) -> list[int]:
        """Return update IDs, treating cleared/omitted names as an empty list."""
        if resolved is not UNSET:
            ids = _normalize_ids(resolved, f"{field} IDs")
            return ids or []
        if raw_names is None:
            return []
        if raw_names is UNSET:
            return []
        raise ValidationError(f"{field} names must be resolved to IDs before rendering")

    def _deadline_changes(self, value: Any, current_task: dict[str, Any]) -> dict[str, Any]:
        """Return deadline fields only when the requested deadline differs.

        v1 returns both ``due_on`` and ``due_at``; the current timestamp is
        normalized before comparison so equivalent instants do not produce a
        spurious update.
        """
        target = _deadline_fields(value)
        current_due_on = current_task.get("due_on")
        current_due_at = _parse_current_datetime(current_task.get("due_at"))
        if value is None:
            if current_due_on is None and current_due_at is None:
                return {}
            return target
        if isinstance(value, dt.datetime):
            wanted = dt.datetime.fromisoformat(
                target["due_at"].replace("Z", "+00:00")
            )
            if current_due_on is None and current_due_at == wanted:
                return {}
            return target
        if current_due_on == target["due_on"] and current_due_at is None:
            return {}
        return target

    def render_comment(self, text: str) -> dict[str, Any]:
        """Wrap non-empty comment text in the v1 comment envelope."""
        return {"comment": {"content": _require_text(text, "comment content")}}
