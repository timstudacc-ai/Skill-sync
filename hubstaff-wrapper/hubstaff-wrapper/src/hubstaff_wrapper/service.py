"""High-level task create, update, and comment service.

Every write follows the same two-step contract: build a plan with resolved
targets and payload, return it in dry-run mode without remote writes, then send
only when ``dry_run`` is false. Creating a task that fails mid-connection raises
``UnknownWriteOutcomeError`` rather than retrying, because a retry could
duplicate the task.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .client import HubstaffClient
from .errors import ApiError, UnknownWriteOutcomeError, ValidationError
from .maps import IdMapStore
from .models import UNSET, Task, TaskPatch
from .renderer import TaskRenderer
from .resolver import NameResolver


def _task_payload(payload: Any) -> dict[str, Any]:
    if isinstance(payload, dict) and isinstance(payload.get("task"), dict):
        return payload["task"]
    if isinstance(payload, dict) and "id" in payload:
        return payload
    raise ValidationError("Unexpected task response payload")


class HubstaffService:
    """Resolves names, renders payloads, and performs dry-run-guarded writes."""

    def __init__(
        self,
        client: HubstaffClient | None = None,
        *,
        map_path: str | Path | None = None,
        store: IdMapStore | None = None,
        renderer: TaskRenderer | None = None,
    ) -> None:
        self.client = client or HubstaffClient()
        self.store = store or IdMapStore(map_path)
        self.resolver = NameResolver(self.client, self.store)
        self.renderer = renderer or TaskRenderer()

    def _create_ids(
        self, task: Task, project_id: int
    ) -> tuple[Any, Any, Any]:
        """Resolve create-time assignee, label, and follower names once per project."""
        assignee_ids: Any = UNSET
        label_ids: Any = UNSET
        follower_ids: Any = UNSET
        if task.assignees is not UNSET and task.assignees is not None:
            assignee_ids = self.resolver.resolve_member_ids(
                project_id, task.assignees
            )
        if task.labels is not UNSET and task.labels is not None:
            label_ids = self.resolver.resolve_label_ids(project_id, task.labels)
        if task.followers is not UNSET and task.followers is not None:
            follower_ids = self.resolver.resolve_member_ids(
                project_id, task.followers
            )
        return assignee_ids, label_ids, follower_ids

    def build_create(self, task: Task) -> dict[str, Any]:
        """Resolve the target project/list and render the create payload without writing."""
        if not isinstance(task, Task):
            raise ValidationError("task must be a Task instance")
        if task.project_name is UNSET or task.project_name is None:
            raise ValidationError("create requires project_name")
        if task.list_name is UNSET or task.list_name is None:
            raise ValidationError("create requires list_name")
        project = self.resolver.resolve_project(str(task.project_name))
        project_id = int(project["id"])
        target_list = self.resolver.resolve_list(project_id, str(task.list_name))
        list_id = int(target_list["id"])
        assignee_ids, label_ids, follower_ids = self._create_ids(task, project_id)
        payload = self.renderer.render_create(
            task,
            assignee_ids=assignee_ids,
            label_ids=label_ids,
            follower_ids=follower_ids,
        )
        target = {
            "project_id": project_id,
            "project_name": project.get("name"),
            "list_id": list_id,
            "list_name": target_list.get("name"),
        }
        return {"target": target, "payload": payload}

    def create_task(self, task: Task, *, dry_run: bool = False) -> dict[str, Any]:
        """Create a task unless ``dry_run``; cache the new task ID on success."""
        plan = self.build_create(task)
        if dry_run:
            plan["changed"] = True
            return plan
        try:
            response = self.client.create_task(
                plan["target"]["list_id"], plan["payload"]
            )
        except ApiError as exc:
            if exc.status == 0:
                raise UnknownWriteOutcomeError(
                    "Create request outcome is unknown because the connection failed "
                    "after sending; verify in Hubstaff before retrying."
                ) from exc
            raise
        created = _task_payload(response)
        if created.get("subject") is None:
            created["subject"] = plan["payload"]["task"]["subject"]
        self.store.add_task(
            str(created["subject"]),
            task_id=int(created["id"]),
            project_id=plan["target"]["project_id"],
            list_id=int(created.get("list_id") or plan["target"]["list_id"]),
        )
        plan["task"] = created
        plan["changed"] = True
        return plan

    def _project_id_for_task(
        self, task: dict[str, Any], subject: str
    ) -> int | None:
        """Find the project ID from the task's list, then the cached task entry."""
        list_obj = task.get("list")
        if isinstance(list_obj, dict) and isinstance(list_obj.get("project_id"), int):
            return list_obj["project_id"]
        task_id = task.get("id")
        for entry in self.store.find_tasks(subject):
            if entry.get("task_id") == task_id and isinstance(
                entry.get("project_id"), int
            ):
                return entry["project_id"]
        return None

    def _update_ids(
        self, patch: TaskPatch, project_id: int | None
    ) -> tuple[Any, Any]:
        """Resolve assignee/label names, treating explicit ``None`` as an empty list."""
        assignee_ids: Any = UNSET
        label_ids: Any = UNSET
        if patch.assignees is not UNSET:
            if patch.assignees is None:
                assignee_ids = []
            else:
                if project_id is None:
                    raise ValidationError(
                        "Cannot resolve assignees without a project id"
                    )
                assignee_ids = self.resolver.resolve_member_ids(
                    project_id, patch.assignees
                )
        if patch.labels is not UNSET:
            if patch.labels is None:
                label_ids = []
            else:
                if project_id is None:
                    raise ValidationError("Cannot resolve labels without a project id")
                label_ids = self.resolver.resolve_label_ids(project_id, patch.labels)
        return assignee_ids, label_ids

    def update_task(
        self,
        task_display_name: str,
        patch: TaskPatch,
        *,
        project_name: str | None = None,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Fetch the task fresh, render a changed-only patch, and apply it unless dry-run.

        The fresh read is required because v1 has no lock version; a subject
        change invalidates the old cache key before the new subject is cached.
        """
        if not isinstance(patch, TaskPatch):
            raise ValidationError("patch must be a TaskPatch instance")
        resolved = self.resolver.resolve_task(
            task_display_name, project_name=project_name
        )
        task_id = int(resolved["id"])
        current = _task_payload(self.client.get_task(task_id))
        project_id = self._project_id_for_task(
            current, str(current.get("subject") or task_display_name)
        )
        assignee_ids, label_ids = self._update_ids(patch, project_id)
        payload = self.renderer.render_update(
            patch, current, assignee_ids=assignee_ids, label_ids=label_ids
        )
        target = {
            "task_id": task_id,
            "project_id": project_id,
            "list_id": current.get("list_id"),
            "subject": current.get("subject"),
        }
        result: dict[str, Any] = {
            "target": target,
            "payload": payload,
            "changed": bool(payload["task"]),
        }
        if dry_run or not payload["task"]:
            return result
        response = self.client.update_task(task_id, payload)
        updated = _task_payload(response)
        old_subject = str(current.get("subject") or task_display_name)
        new_subject = str(updated.get("subject") or old_subject)
        if new_subject != old_subject:
            self.store.invalidate_task(task_id)
        self.store.add_task(
            new_subject,
            task_id=task_id,
            project_id=project_id,
            list_id=updated.get("list_id", current.get("list_id")),
        )
        result["task"] = updated
        return result

    def add_comment(
        self,
        task_display_name: str,
        text: str,
        *,
        project_name: str | None = None,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Append a plain-text comment to a task unless ``dry_run``."""
        payload = self.renderer.render_comment(text)
        resolved = self.resolver.resolve_task(
            task_display_name, project_name=project_name
        )
        task_id = int(resolved["id"])
        target = {"task_id": task_id, "subject": resolved.get("subject")}
        result: dict[str, Any] = {"target": target, "payload": payload}
        if dry_run:
            return result
        response = self.client.create_comment(task_id, payload)
        comment = response.get("comment") if isinstance(response, dict) else None
        result["comment"] = comment if isinstance(comment, dict) else response
        return result
