"""Resolve human-readable names to numeric Hubstaff Tasks v1 IDs.

Resolution is exact after trimming and NFC normalization; there is no fuzzy
matching. Cached IDs are revalidated with a fresh GET before use, and stale
entries (400/403/404, renamed resources) are invalidated and re-resolved.
Ambiguous names raise ``AmbiguousNameError`` and are never cached.
"""

from __future__ import annotations

from typing import Any, Iterable

from .client import HubstaffClient
from .errors import AmbiguousNameError, ApiError, NotFoundError, ValidationError
from .maps import IdMapStore, normalize_name


class NameResolver:
    """Maps project, task, list, member, and label names to v1 records."""

    def __init__(self, client: HubstaffClient, store: IdMapStore) -> None:
        self.client = client
        self.store = store

    def _require_name(self, value: Any, field: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValidationError(f"{field} must be a non-empty string")
        return normalize_name(value)

    def resolve_project(
        self, project_name: str, *, include_archived: bool = False
    ) -> dict[str, Any]:
        """Return the unique project record with an exact normalized name.

        Cached entries are verified individually; if none survives, the
        active (and optionally archived) project list is scanned and the
        winner is cached.
        """
        wanted = self._require_name(project_name, "project_name")
        cached_matches: list[dict[str, Any]] = []
        for entry in self.store.find_projects(project_name):
            project_id = entry.get("project_id")
            if not isinstance(project_id, int):
                continue
            try:
                payload = self.client.get_project(project_id)
            except ApiError as exc:
                if exc.status in (400, 403, 404):
                    self.store.invalidate_project(project_id)
                    continue
                raise
            project = payload.get("project") if isinstance(payload, dict) else None
            if not isinstance(project, dict):
                self.store.invalidate_project(project_id)
                continue
            if normalize_name(str(project.get("name", ""))) != wanted:
                self.store.invalidate_project(project_id)
                continue
            if project.get("archived") and not include_archived:
                continue
            cached_matches.append(project)
        if len(cached_matches) == 1:
            return cached_matches[0]
        if len(cached_matches) > 1:
            raise AmbiguousNameError("project", project_name, cached_matches)

        statuses = ["active"]
        if include_archived:
            statuses.append("archived")
        projects: dict[int, dict[str, Any]] = {}
        for status in statuses:
            for project in self.client.list_projects(status):
                if isinstance(project.get("id"), int):
                    projects[project["id"]] = project
        matches = [
            project
            for project in projects.values()
            if normalize_name(str(project.get("name", ""))) == wanted
            and (include_archived or not project.get("archived"))
        ]
        if not matches:
            raise NotFoundError(f"Project not found: {project_name!r}")
        if len(matches) > 1:
            raise AmbiguousNameError("project", project_name, matches)
        project = matches[0]
        self.store.add_project(
            str(project.get("name", project_name)),
            project_id=int(project["id"]),
            organization_id=project.get("organization_id"),
        )
        return project

    def resolve_task(
        self, subject: str, *, project_name: str | None = None
    ) -> dict[str, Any]:
        """Return the unique task whose ``subject`` matches exactly.

        Passing ``project_name`` narrows both cache validation and the fallback
        scan to that project, which is required when two projects reuse a task
        title. A single match is cached under its current subject.
        """
        wanted = self._require_name(subject, "task_display_name")
        project_filter: int | None = None
        if project_name is not None:
            project_filter = int(
                self.resolve_project(project_name, include_archived=True)["id"]
            )

        cached_matches: list[tuple[dict[str, Any], int]] = []
        for entry in self.store.find_tasks(subject):
            task_id = entry.get("task_id")
            if not isinstance(task_id, int):
                continue
            if project_filter is not None and entry.get("project_id") != project_filter:
                continue
            try:
                payload = self.client.get_task(task_id)
            except ApiError as exc:
                if exc.status in (400, 403, 404):
                    self.store.invalidate_task(task_id)
                    continue
                raise
            task = payload.get("task") if isinstance(payload, dict) else None
            if not isinstance(task, dict):
                self.store.invalidate_task(task_id)
                continue
            if normalize_name(str(task.get("subject", ""))) != wanted:
                self.store.invalidate_task(task_id)
                continue
            project_id = self._task_project_id(task, entry.get("project_id"))
            if project_id is None:
                self.store.invalidate_task(task_id)
                continue
            if project_filter is not None and project_id != project_filter:
                continue
            cached_matches.append((task, project_id))
        if len(cached_matches) == 1:
            return cached_matches[0][0]
        if len(cached_matches) > 1:
            raise AmbiguousNameError(
                "task", subject, [self._candidate(task, pid) for task, pid in cached_matches]
            )

        projects = (
            [self.resolve_project(project_name, include_archived=True)]
            if project_name is not None
            else self.client.list_projects("active")
        )
        matches: list[tuple[dict[str, Any], int]] = []
        for project in projects:
            project_id = project.get("id")
            if not isinstance(project_id, int):
                continue
            if project_filter is not None and project_id != project_filter:
                continue
            try:
                tasks = self.client.list_project_tasks(project_id)
            except ApiError as exc:
                if exc.status == 404:
                    continue
                raise
            for task in tasks:
                if normalize_name(str(task.get("subject", ""))) == wanted:
                    matches.append((task, project_id))

        if not matches:
            raise NotFoundError(f"Task not found: {subject!r}")
        if len(matches) > 1:
            raise AmbiguousNameError(
                "task", subject, [self._candidate(task, pid) for task, pid in matches]
            )
        task, project_id = matches[0]
        self.store.add_task(
            str(task.get("subject", subject)),
            task_id=int(task["id"]),
            project_id=project_id,
            list_id=task.get("list_id"),
        )
        return task

    @staticmethod
    def _task_project_id(task: dict[str, Any], fallback: Any) -> int | None:
        """Prefer the task's embedded list project; fall back to the cache row."""
        list_obj = task.get("list")
        if isinstance(list_obj, dict) and isinstance(list_obj.get("project_id"), int):
            return list_obj["project_id"]
        if isinstance(fallback, int):
            return fallback
        return None

    @staticmethod
    def _candidate(task: dict[str, Any], project_id: int) -> dict[str, Any]:
        """Shape one ambiguous-match row for the error message and caller."""
        return {
            "id": task.get("id"),
            "subject": task.get("subject"),
            "project_id": project_id,
        }

    def resolve_list(
        self, project_id: int, list_name: str, *, include_done: bool = False
    ) -> dict[str, Any]:
        """Return the unique list in a project; done-type lists are excluded by default."""
        wanted = self._require_name(list_name, "list_name")
        lists = self.client.list_project_lists(project_id)
        matches = [
            item
            for item in lists
            if normalize_name(str(item.get("name", ""))) == wanted
            and (include_done or item.get("type") != "done")
        ]
        if not matches:
            raise NotFoundError(
                f"List not found in project {project_id}: {list_name!r}"
            )
        if len(matches) > 1:
            raise AmbiguousNameError("list", list_name, matches)
        return matches[0]

    def resolve_member_ids(
        self, project_id: int, names: Iterable[str] | None
    ) -> list[int]:
        """Resolve member names (or emails/screen names) to unique project member IDs.

        Duplicate resolved IDs are collapsed so listing the same person twice
        does not send duplicate IDs in the payload.
        """
        if names is None:
            return []
        requested = list(names)
        if not requested:
            return []
        members = self.client.list_project_members(project_id)
        result: list[int] = []
        for raw_name in requested:
            wanted = self._require_name(raw_name, "member name")
            matches = [
                member
                for member in members
                if wanted
                in {
                    normalize_name(str(member.get("name", ""))),
                    normalize_name(str(member.get("email", ""))),
                    normalize_name(str(member.get("screen_name", ""))),
                }
            ]
            if not matches:
                raise NotFoundError(
                    f"Project member not found in project {project_id}: {raw_name!r}"
                )
            if len(matches) > 1:
                raise AmbiguousNameError("member", raw_name, matches)
            member_id = matches[0].get("id")
            if not isinstance(member_id, int):
                raise ValidationError(f"Member without numeric id: {raw_name!r}")
            if member_id not in result:
                result.append(member_id)
        return result

    def resolve_label_ids(
        self, project_id: int, names: Iterable[str] | None
    ) -> list[int]:
        """Resolve exact project label names to unique label IDs."""
        if names is None:
            return []
        requested = list(names)
        if not requested:
            return []
        labels = self.client.list_project_labels(project_id)
        result: list[int] = []
        for raw_name in requested:
            wanted = self._require_name(raw_name, "label name")
            matches = [
                label
                for label in labels
                if normalize_name(str(label.get("name", ""))) == wanted
            ]
            if not matches:
                raise NotFoundError(
                    f"Project label not found in project {project_id}: {raw_name!r}"
                )
            if len(matches) > 1:
                raise AmbiguousNameError("label", raw_name, matches)
            label_id = matches[0].get("id")
            if not isinstance(label_id, int):
                raise ValidationError(f"Label without numeric id: {raw_name!r}")
            if label_id not in result:
                result.append(label_id)
        return result
