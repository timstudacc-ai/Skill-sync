from __future__ import annotations

import pytest

from hubstaff_wrapper.errors import AmbiguousNameError, ApiError, NotFoundError
from hubstaff_wrapper.maps import IdMapStore
from hubstaff_wrapper.resolver import NameResolver


def _setup_projects(client):
    client.projects["active"] = [
        {"id": 1, "name": "Alpha", "archived": False, "organization_id": 10},
        {"id": 2, "name": "Beta", "archived": False, "organization_id": 10},
    ]
    client.projects["archived"] = [
        {"id": 3, "name": "Old", "archived": True, "organization_id": 10}
    ]
    client.tasks[1] = [
        {
            "id": 11,
            "subject": "Target",
            "list_id": 101,
            "list": {"id": 101, "name": "Todo", "project_id": 1},
        }
    ]
    client.tasks[2] = [
        {
            "id": 21,
            "subject": "Other",
            "list_id": 201,
            "list": {"id": 201, "name": "Todo", "project_id": 2},
        }
    ]
    client.lists[1] = [
        {"id": 101, "name": "Todo", "project_id": 1, "type": "normal"},
        {"id": 102, "name": "Done", "project_id": 1, "type": "done"},
    ]
    client.members[1] = [
        {"id": 5, "name": "Ann Smith", "email": "ann@example.com", "screen_name": "ann"},
        {"id": 6, "name": "Bob", "email": "bob@example.com", "screen_name": "bob"},
    ]
    client.labels[1] = [
        {"id": 7, "name": "Bug", "project_id": 1},
        {"id": 8, "name": "Feature", "project_id": 1},
    ]


def test_resolve_project_caches_and_handles_archived(tmp_path, fake_client):
    _setup_projects(fake_client)
    store = IdMapStore(tmp_path)
    resolver = NameResolver(fake_client, store)
    project = resolver.resolve_project("Alpha")
    assert project["id"] == 1
    assert store.find_projects("Alpha")[0]["project_id"] == 1
    fake_client.calls.clear()
    assert resolver.resolve_project("Alpha")["id"] == 1
    assert ("get_project", 1) in fake_client.calls
    assert ("list_projects", "active") not in fake_client.calls
    with pytest.raises(NotFoundError):
        resolver.resolve_project("Old")
    assert resolver.resolve_project("Old", include_archived=True)["id"] == 3


def test_resolve_project_invalidates_cache_on_404(tmp_path, fake_client):
    _setup_projects(fake_client)
    store = IdMapStore(tmp_path)
    store.add_project("Alpha", project_id=999, organization_id=10)
    resolver = NameResolver(fake_client, store)
    assert resolver.resolve_project("Alpha")["id"] == 1
    assert not any(item.get("project_id") == 999 for item in store.find_projects("Alpha"))


def test_resolve_task_scans_and_caches(tmp_path, fake_client):
    _setup_projects(fake_client)
    store = IdMapStore(tmp_path)
    resolver = NameResolver(fake_client, store)
    task = resolver.resolve_task("Target")
    assert task["id"] == 11
    entry = store.find_tasks("Target")[0]
    assert entry["project_id"] == 1 and entry["list_id"] == 101
    fake_client.calls.clear()
    assert resolver.resolve_task("Target")["id"] == 11
    assert ("list_project_tasks", 1) not in fake_client.calls
    assert ("get_task", 11) in fake_client.calls


def test_resolve_task_project_hint_narrows_scan(tmp_path, fake_client):
    _setup_projects(fake_client)
    resolver = NameResolver(fake_client, IdMapStore(tmp_path))
    task = resolver.resolve_task("Other", project_name="Beta")
    assert task["id"] == 21
    assert ("list_project_tasks", 1) not in fake_client.calls


def test_resolve_ambiguous_task_raises_and_does_not_cache(tmp_path, fake_client):
    _setup_projects(fake_client)
    fake_client.tasks[2].append(
        {
            "id": 22,
            "subject": "Target",
            "list_id": 201,
            "list": {"id": 201, "name": "Todo", "project_id": 2},
        }
    )
    store = IdMapStore(tmp_path)
    resolver = NameResolver(fake_client, store)
    with pytest.raises(AmbiguousNameError) as excinfo:
        resolver.resolve_task("Target")
    assert {item["id"] for item in excinfo.value.candidates} == {11, 22}
    assert store.find_tasks("Target") == []


def test_resolve_task_invalidates_renamed_or_missing_cache(tmp_path, fake_client):
    _setup_projects(fake_client)
    store = IdMapStore(tmp_path)
    store.add_task("Target", task_id=11, project_id=1, list_id=101)
    fake_client.tasks[1][0]["subject"] = "Renamed"
    fake_client.task_details[11] = fake_client.tasks[1][0]
    resolver = NameResolver(fake_client, store)
    with pytest.raises(NotFoundError):
        resolver.resolve_task("Target")
    assert store.find_tasks("Target") == []

    fake_client.tasks[1].clear()
    store.add_task("Renamed", task_id=11, project_id=1, list_id=101)
    fake_client.error_on_get_task[11] = ApiError(404, "GET", "/tasks/11", "gone")
    with pytest.raises(NotFoundError):
        resolver.resolve_task("Renamed")
    assert store.find_tasks("Renamed") == []


def test_resolve_list_excludes_done_unless_requested(tmp_path, fake_client):
    _setup_projects(fake_client)
    resolver = NameResolver(fake_client, IdMapStore(tmp_path))
    with pytest.raises(NotFoundError):
        resolver.resolve_list(1, "Done")
    assert resolver.resolve_list(1, "Done", include_done=True)["id"] == 102
    assert resolver.resolve_list(1, "Todo")["id"] == 101


def test_resolve_members_and_labels_by_identity(tmp_path, fake_client):
    _setup_projects(fake_client)
    resolver = NameResolver(fake_client, IdMapStore(tmp_path))
    assert resolver.resolve_member_ids(1, ["ann@example.com", "Ann Smith"]) == [5]
    assert resolver.resolve_label_ids(1, ["Bug", "Feature"]) == [7, 8]
    with pytest.raises(NotFoundError):
        resolver.resolve_member_ids(1, ["Nobody"])
    with pytest.raises(NotFoundError):
        resolver.resolve_label_ids(1, ["Missing"])
    fake_client.members[1].append(
        {"id": 9, "name": "Ann Smith", "email": "ann2@example.com", "screen_name": "a2"}
    )
    with pytest.raises(AmbiguousNameError):
        resolver.resolve_member_ids(1, ["Ann Smith"])


def test_unicode_nfc_normalization(tmp_path, fake_client):
    _setup_projects(fake_client)
    fake_client.tasks[1][0]["subject"] = "Cafe\u0301"
    resolver = NameResolver(fake_client, IdMapStore(tmp_path))
    assert resolver.resolve_task("Caf\u00e9")["id"] == 11
