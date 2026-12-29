"""Persistent name-to-ID caches and atomic JSON writes.

Cache entries are hints only: the resolver revalidates each cached ID with a
fresh API read before trusting it. Corrupt or schema-mismatched cache files
are silently discarded because losing a cache must never break a lookup.
"""

from __future__ import annotations

import json
import os
import tempfile
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1


def normalize_name(value: str) -> str:
    """Trim and Unicode-NFC-normalize a name for exact comparison and cache keys."""
    if not isinstance(value, str):
        raise TypeError("name must be a string")
    return unicodedata.normalize("NFC", value).strip()


def default_map_dir() -> Path:
    """Return the default cache directory, honoring XDG_CACHE_HOME."""
    base = os.environ.get("XDG_CACHE_HOME")
    root = Path(base) if base else Path.home() / ".cache"
    return root / "hubstaff-wrapper"


def write_json_atomic(path: str | Path, data: Any) -> None:
    """Write UTF-8 JSON through a sibling temp file and atomic replace.

    The temporary file is created with mode 0600 before replacing the target,
    so readers never observe a partial file and the output is not world-readable.
    """
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(
        dir=str(target.parent), prefix=f".{target.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temp_name, 0o600)
        os.replace(temp_name, target)
    except BaseException:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


class IdMapStore:
    """Loads, updates, and saves the task and project ID map files.

    Each file carries ``schema_version`` and a single section. A file with the
    wrong version or malformed structure is treated as empty rather than
    migrated, because the cache is disposable.
    """

    def __init__(self, directory: str | Path | None = None) -> None:
        self.directory = Path(directory) if directory else default_map_dir()
        self.tasks_path = self.directory / "task_to_id_map.json"
        self.projects_path = self.directory / "project_to_id_map.json"
        self._tasks = self._load(self.tasks_path, "tasks")
        self._projects = self._load(self.projects_path, "projects")

    @staticmethod
    def _empty() -> dict[str, Any]:
        return {"schema_version": SCHEMA_VERSION, "tasks": {}, "projects": {}}

    def _load(self, path: Path, section: str) -> dict[str, list[dict[str, Any]]]:
        """Load one section, discarding the whole file on version/shape mismatch."""
        if not path.is_file():
            return {}
        try:
            with path.open("r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            return {}
        if not isinstance(data, dict) or data.get("schema_version") != SCHEMA_VERSION:
            return {}
        section_data = data.get(section)
        if not isinstance(section_data, dict):
            return {}
        return {
            key: [item for item in value if isinstance(item, dict)]
            for key, value in section_data.items()
            if isinstance(value, list)
        }

    def _save_tasks(self) -> None:
        write_json_atomic(
            self.tasks_path,
            {"schema_version": SCHEMA_VERSION, "tasks": self._tasks},
        )

    def _save_projects(self) -> None:
        write_json_atomic(
            self.projects_path,
            {"schema_version": SCHEMA_VERSION, "projects": self._projects},
        )

    def find_tasks(self, subject: str) -> list[dict[str, Any]]:
        """Return cached task entries whose normalized subject matches."""
        return [dict(item) for item in self._tasks.get(normalize_name(subject), [])]

    def add_task(
        self,
        subject: str,
        *,
        task_id: int,
        project_id: int | None,
        list_id: int | None,
    ) -> None:
        """Record a resolved task under its normalized subject, replacing any old row."""
        key = normalize_name(subject)
        entries = self._tasks.setdefault(key, [])
        entries[:] = [item for item in entries if item.get("task_id") != task_id]
        entries.append(
            {
                "task_id": int(task_id),
                "subject": subject,
                "project_id": int(project_id) if project_id is not None else None,
                "list_id": int(list_id) if list_id is not None else None,
                "resolved_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        self._save_tasks()

    def invalidate_task(self, task_id: int) -> bool:
        """Drop every cache entry for ``task_id``; return whether one was removed."""
        removed = False
        for key in list(self._tasks):
            entries = self._tasks[key]
            kept = [item for item in entries if item.get("task_id") != task_id]
            if len(kept) != len(entries):
                removed = True
            if kept:
                self._tasks[key] = kept
            else:
                del self._tasks[key]
        if removed:
            self._save_tasks()
        return removed

    def find_projects(self, name: str) -> list[dict[str, Any]]:
        """Return cached project entries whose normalized name matches."""
        return [dict(item) for item in self._projects.get(normalize_name(name), [])]

    def add_project(
        self, name: str, *, project_id: int, organization_id: int | None
    ) -> None:
        """Record a resolved project under its normalized name, replacing any old row."""
        key = normalize_name(name)
        entries = self._projects.setdefault(key, [])
        entries[:] = [item for item in entries if item.get("project_id") != project_id]
        entries.append(
            {
                "project_id": int(project_id),
                "name": name,
                "organization_id": int(organization_id)
                if organization_id is not None
                else None,
                "resolved_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        self._save_projects()

    def invalidate_project(self, project_id: int) -> bool:
        """Drop every cache entry for ``project_id``; return whether one was removed."""
        removed = False
        for key in list(self._projects):
            entries = self._projects[key]
            kept = [item for item in entries if item.get("project_id") != project_id]
            if len(kept) != len(entries):
                removed = True
            if kept:
                self._projects[key] = kept
            else:
                del self._projects[key]
        if removed:
            self._save_projects()
        return removed
