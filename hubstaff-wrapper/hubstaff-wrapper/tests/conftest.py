from __future__ import annotations

import json
from typing import Any

import pytest


class FakeResponse:
    def __init__(
        self,
        status_code: int = 200,
        payload: Any = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.status_code = status_code
        self._payload = payload
        self.headers = headers or {}
        self.text = json.dumps(payload) if payload is not None else ""
        self.content = self.text.encode("utf-8")

    def json(self) -> Any:
        if self._payload is None:
            raise ValueError("no json")
        return self._payload


class FakeSession:
    def __init__(self, responses: list[FakeResponse] | None = None) -> None:
        self.responses = list(responses or [])
        self.calls: list[dict[str, Any]] = []

    def request(self, method: str, url: str, **kwargs: Any) -> FakeResponse:
        self.calls.append({"method": method, "url": url, **kwargs})
        if not self.responses:
            return FakeResponse(200, {})
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


class FakeClient:
    def __init__(self) -> None:
        self.projects: dict[str, list[dict[str, Any]]] = {"active": [], "archived": []}
        self.project_details: dict[int, dict[str, Any]] = {}
        self.lists: dict[int, list[dict[str, Any]]] = {}
        self.tasks: dict[int, list[dict[str, Any]]] = {}
        self.task_details: dict[int, dict[str, Any]] = {}
        self.members: dict[int, list[dict[str, Any]]] = {}
        self.labels: dict[int, list[dict[str, Any]]] = {}
        self.attachments: dict[int, list[dict[str, Any]]] = {}
        self.calls: list[tuple[str, Any]] = []
        self.created_tasks: list[tuple[int, dict[str, Any]]] = []
        self.updated_tasks: list[tuple[int, dict[str, Any]]] = []
        self.created_comments: list[tuple[int, dict[str, Any]]] = []
        self.error_on_get_task: dict[int, Exception] = {}
        self.create_error: Exception | None = None

    def list_projects(self, status: str = "active") -> list[dict[str, Any]]:
        self.calls.append(("list_projects", status))
        return [dict(item) for item in self.projects.get(status, [])]

    def get_project(self, project_id: int) -> dict[str, Any]:
        self.calls.append(("get_project", project_id))
        if project_id in self.project_details:
            return {"project": dict(self.project_details[project_id])}
        for status in ("active", "archived"):
            for project in self.projects[status]:
                if project.get("id") == project_id:
                    return {"project": dict(project)}
        from hubstaff_wrapper.errors import ApiError

        raise ApiError(404, "GET", f"/projects/{project_id}", "not found")

    def list_project_lists(
        self, project_id: int, *, include_removed: bool = False
    ) -> list[dict[str, Any]]:
        self.calls.append(("list_project_lists", project_id))
        return [dict(item) for item in self.lists.get(project_id, [])]

    def list_project_tasks(self, project_id: int) -> list[dict[str, Any]]:
        self.calls.append(("list_project_tasks", project_id))
        return [dict(item) for item in self.tasks.get(project_id, [])]

    def list_project_members(self, project_id: int) -> list[dict[str, Any]]:
        self.calls.append(("list_project_members", project_id))
        return [dict(item) for item in self.members.get(project_id, [])]

    def list_project_labels(self, project_id: int) -> list[dict[str, Any]]:
        self.calls.append(("list_project_labels", project_id))
        return [dict(item) for item in self.labels.get(project_id, [])]

    def get_task(self, task_id: int) -> dict[str, Any]:
        self.calls.append(("get_task", task_id))
        if task_id in self.error_on_get_task:
            raise self.error_on_get_task[task_id]
        if task_id in self.task_details:
            return {"task": dict(self.task_details[task_id])}
        for project_id, tasks in self.tasks.items():
            for task in tasks:
                if task.get("id") == task_id:
                    detail = dict(task)
                    detail.setdefault("list", {"project_id": project_id})
                    return {"task": detail}
        from hubstaff_wrapper.errors import ApiError

        raise ApiError(404, "GET", f"/tasks/{task_id}", "not found")

    def update_task(self, task_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(("update_task", task_id))
        self.updated_tasks.append((task_id, payload))
        current = dict(self.task_details[task_id])
        current.update(payload.get("task", {}))
        self.task_details[task_id] = current
        return {"task": dict(current)}

    def create_task(self, list_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(("create_task", list_id))
        if self.create_error is not None:
            raise self.create_error
        self.created_tasks.append((list_id, payload))
        created = {"id": 9001, "list_id": list_id, **payload.get("task", {})}
        return {"task": created}

    def list_task_attachments(self, task_id: int) -> list[dict[str, Any]]:
        self.calls.append(("list_task_attachments", task_id))
        return [dict(item) for item in self.attachments.get(task_id, [])]

    def create_comment(self, task_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(("create_comment", task_id))
        self.created_comments.append((task_id, payload))
        return {"comment": {"id": 5, "task_id": task_id, **payload["comment"]}}


@pytest.fixture
def fake_client() -> FakeClient:
    return FakeClient()
