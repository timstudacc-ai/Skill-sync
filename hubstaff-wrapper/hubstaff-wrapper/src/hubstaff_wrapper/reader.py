"""Read one task into a self-contained JSON snapshot.

The snapshot combines the task itself with attachment metadata and best-effort
project, member, and label lookups. Optional enrichment failures degrade to
null/empty values because the task record alone is still useful; they never
fail the whole read. The file is written atomically.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .client import HubstaffClient
from .errors import ApiError, HubstaffError
from .maps import IdMapStore, write_json_atomic
from .resolver import NameResolver

ATTACHMENT_FIELDS = (
    "id",
    "file_name",
    "user_id",
    "task_id",
    "created_at",
    "updated_at",
)


def _task_payload(payload: Any) -> dict[str, Any]:
    """Accept either the ``{"task": ...}`` envelope or a bare task object."""
    if isinstance(payload, dict) and isinstance(payload.get("task"), dict):
        return payload["task"]
    if isinstance(payload, dict) and "id" in payload:
        return payload
    raise HubstaffError("Unexpected task response payload")


def _name_map(
    ids: list[Any], records: list[dict[str, Any]]
) -> dict[str, str]:
    """Map each task ID to its display name, skipping IDs absent from ``records``."""
    by_id = {
        record.get("id"): str(
            record.get("name") or record.get("screen_name") or record.get("email") or ""
        )
        for record in records
        if isinstance(record.get("id"), int)
    }
    return {str(item): by_id[item] for item in ids if item in by_id}


def fetch_task_info(
    task_display_name: str,
    *,
    output_path: str | Path,
    project_name: str | None = None,
    map_path: str | Path | None = None,
    timeout: int = 30,
    client: HubstaffClient | None = None,
) -> dict[str, Any]:
    """Resolve a task by display name, build its JSON snapshot, and write it atomically.

    ``field_sources`` records which v1 endpoints supplied each section so
    consumers can tell an absent project/attachment from a failed lookup.
    """
    api = client or HubstaffClient(timeout=timeout)
    store = IdMapStore(map_path)
    resolver = NameResolver(api, store)
    resolved = resolver.resolve_task(task_display_name, project_name=project_name)
    task_id = int(resolved["id"])

    task = _task_payload(api.get_task(task_id))
    attachments_raw = api.list_task_attachments(task_id)
    attachments = [
        {field: item.get(field) for field in ATTACHMENT_FIELDS}
        for item in attachments_raw
        if isinstance(item, dict)
    ]

    field_sources = {
        "task": f"GET /v1/tasks/{task_id}",
        "attachments": f"GET /v1/tasks/{task_id}/attachments",
    }

    list_obj = task.get("list") if isinstance(task.get("list"), dict) else None
    project_id = None
    if list_obj and isinstance(list_obj.get("project_id"), int):
        project_id = list_obj["project_id"]

    project = None
    members: list[dict[str, Any]] = []
    labels: list[dict[str, Any]] = []
    if project_id is not None:
        try:
            project_payload = api.get_project(project_id)
            if isinstance(project_payload, dict):
                project = project_payload.get("project") or project_payload
            field_sources["project"] = f"GET /v1/projects/{project_id}"
        except ApiError:
            project = None
        try:
            members = api.list_project_members(project_id)
            field_sources["members"] = f"GET /v1/projects/{project_id}/members"
        except ApiError:
            members = []
        try:
            labels = api.list_project_labels(project_id)
            field_sources["labels"] = f"GET /v1/projects/{project_id}/labels"
        except ApiError:
            labels = []

    assignee_ids = list(task.get("assignee_ids") or [])
    follower_ids = list(task.get("follower_ids") or [])
    label_ids = list(task.get("label_ids") or [])

    resolved_names: dict[str, Any] = {
        "project": project.get("name") if isinstance(project, dict) else None,
        "list": list_obj.get("name") if isinstance(list_obj, dict) else None,
        "assignees": _name_map(assignee_ids, members),
        "followers": _name_map(follower_ids, members),
        "labels": _name_map(label_ids, labels),
    }

    info: dict[str, Any] = {
        "task_id": task_id,
        "subject": task.get("subject"),
        "description": task.get("description"),
        "deadline": {
            "start_on": task.get("start_on"),
            "due_on": task.get("due_on"),
            "due_at": task.get("due_at"),
            "done_at": task.get("done_at"),
        },
        "estimate_hours": task.get("estimate_hours"),
        "author_id": task.get("author_id"),
        "assignee_ids": assignee_ids,
        "follower_ids": follower_ids,
        "mention_ids": list(task.get("mention_ids") or []),
        "label_ids": label_ids,
        "position": task.get("position"),
        "status": task.get("status"),
        "done": task.get("done"),
        "list_id": task.get("list_id"),
        "list": {key: value for key, value in (list_obj or {}).items()},
        "timestamps": {
            "created_at": task.get("created_at"),
            "updated_at": task.get("updated_at"),
        },
        "project": {key: value for key, value in (project or {}).items()},
        "resolved_names": resolved_names,
        "attachments": attachments,
        "field_sources": field_sources,
    }
    write_json_atomic(output_path, info)
    return info
