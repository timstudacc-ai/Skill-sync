from __future__ import annotations

import datetime as dt
import json

import pytest

from hubstaff_wrapper.errors import ApiError, UnknownWriteOutcomeError, ValidationError
from hubstaff_wrapper.maps import IdMapStore
from hubstaff_wrapper.models import Task, TaskPatch
from hubstaff_wrapper.reader import fetch_task_info
from hubstaff_wrapper.service import HubstaffService


def _seed(client):
    client.projects["active"] = [
        {"id": 1, "name": "Project A", "archived": False, "organization_id": 10}
    ]
    client.lists[1] = [{"id": 101, "name": "Todo", "project_id": 1, "type": "normal"}]
    base_task = {
        "id": 11,
        "subject": "Target task",
        "description": "Current text",
        "author_id": 4,
        "assignee_ids": [5],
        "estimate_hours": 2.0,
        "follower_ids": [],
        "mention_ids": [],
        "label_ids": [7],
        "position": 1,
        "list_id": 101,
        "done": False,
        "status": "open",
        "list": {"id": 101, "name": "Todo", "project_id": 1, "type": "normal"},
        "start_on": None,
        "due_on": "2026-01-05",
        "due_at": None,
        "done_at": None,
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-02T00:00:00Z",
    }
    client.tasks[1] = [base_task]
    client.task_details[11] = dict(base_task)
    client.members[1] = [
        {"id": 5, "name": "Ann", "email": "ann@example.com", "screen_name": "ann"},
        {"id": 6, "name": "Bob", "email": "bob@example.com", "screen_name": "bob"},
    ]
    client.labels[1] = [{"id": 7, "name": "Bug", "project_id": 1}]
    client.attachments[11] = [
        {
            "id": 3,
            "file_name": "spec.pdf",
            "user_id": 5,
            "task_id": 11,
            "created_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:00Z",
        }
    ]


def test_create_dry_run_resolves_names_without_writing(tmp_path, fake_client):
    _seed(fake_client)
    store = IdMapStore(tmp_path)
    service = HubstaffService(fake_client, store=store)
    task = Task(
        subject="New task",
        description="Body",
        deadline=dt.date(2026, 2, 1),
        estimate_hours=3,
        project_name="Project A",
        list_name="Todo",
        assignees=("Ann",),
        labels=("Bug",),
        followers=("Bob",),
    )
    result = service.create_task(task, dry_run=True)
    assert result["target"]["list_id"] == 101
    assert result["payload"] == {
        "task": {
            "subject": "New task",
            "description": "Body",
            "due_on": "2026-02-01",
            "estimate_hours": 3.0,
            "assignee_ids": [5],
            "label_ids": [7],
            "follower_ids": [6],
        }
    }
    assert fake_client.created_tasks == []
    assert store.find_tasks("New task") == []


def test_create_apply_posts_and_caches_id(tmp_path, fake_client):
    _seed(fake_client)
    store = IdMapStore(tmp_path)
    service = HubstaffService(fake_client, store=store)
    task = Task(subject="New task", project_name="Project A", list_name="Todo")
    result = service.create_task(task)
    assert result["task"]["id"] == 9001
    assert fake_client.created_tasks[0][0] == 101
    entry = store.find_tasks("New task")[0]
    assert entry["task_id"] == 9001 and entry["project_id"] == 1


def test_create_requires_project_and_list(tmp_path, fake_client):
    _seed(fake_client)
    service = HubstaffService(fake_client, store=IdMapStore(tmp_path))
    with pytest.raises(ValidationError):
        service.create_task(Task(subject="X"))
    with pytest.raises(ValidationError):
        service.create_task(Task(subject="X", project_name="Project A"))


def test_create_network_failure_is_unknown_outcome(tmp_path, fake_client):
    _seed(fake_client)
    fake_client.create_error = ApiError(0, "POST", "/lists/101/tasks", "network")
    service = HubstaffService(fake_client, store=IdMapStore(tmp_path))
    task = Task(subject="New", project_name="Project A", list_name="Todo")
    with pytest.raises(UnknownWriteOutcomeError):
        service.create_task(task)
    assert len(fake_client.created_tasks) == 0


def test_update_renders_delta_and_refreshes_map(tmp_path, fake_client):
    _seed(fake_client)
    store = IdMapStore(tmp_path)
    service = HubstaffService(fake_client, store=store)
    result = service.update_task(
        "Target task",
        TaskPatch(subject="Renamed", description="Fresh", estimate_hours=2.0),
        project_name="Project A",
    )
    assert result["payload"] == {
        "task": {"subject": "Renamed", "description": "Fresh"}
    }
    assert fake_client.updated_tasks[0][0] == 11
    assert store.find_tasks("Target task") == []
    assert store.find_tasks("Renamed")[0]["task_id"] == 11


def test_update_dry_run_and_noop(tmp_path, fake_client):
    _seed(fake_client)
    service = HubstaffService(fake_client, store=IdMapStore(tmp_path))
    result = service.update_task(
        "Target task", TaskPatch(estimate_hours=2.0), dry_run=True
    )
    assert result["changed"] is False
    assert fake_client.updated_tasks == []


def test_update_clears_description_and_assignees(tmp_path, fake_client):
    _seed(fake_client)
    service = HubstaffService(fake_client, store=IdMapStore(tmp_path))
    result = service.update_task(
        "Target task", TaskPatch(description=None, assignees=None), dry_run=True
    )
    assert result["payload"] == {
        "task": {"description": None, "assignee_ids": []}
    }


def test_comment_dry_run_and_apply(tmp_path, fake_client):
    _seed(fake_client)
    service = HubstaffService(fake_client, store=IdMapStore(tmp_path))
    dry = service.add_comment("Target task", "Hello", dry_run=True)
    assert dry["target"]["task_id"] == 11
    assert fake_client.created_comments == []
    applied = service.add_comment("Target task", "Hello")
    assert applied["comment"]["content"] == "Hello"
    assert fake_client.created_comments == [(11, {"comment": {"content": "Hello"}})]


def test_reader_writes_json_with_v1_fields(tmp_path, fake_client):
    _seed(fake_client)
    output = tmp_path / "task.json"
    info = fetch_task_info(
        "Target task",
        output_path=output,
        project_name="Project A",
        map_path=tmp_path / "maps",
        client=fake_client,
    )
    data = json.loads(output.read_text(encoding="utf-8"))
    assert data == info
    assert data["task_id"] == 11
    assert data["subject"] == "Target task"
    assert data["description"] == "Current text"
    assert data["deadline"]["due_on"] == "2026-01-05"
    assert data["deadline"]["due_at"] is None
    assert data["estimate_hours"] == 2.0
    assert data["resolved_names"]["project"] == "Project A"
    assert data["resolved_names"]["assignees"] == {"5": "Ann"}
    assert data["resolved_names"]["labels"] == {"7": "Bug"}
    assert data["attachments"][0]["file_name"] == "spec.pdf"
    assert data["field_sources"]["task"] == "GET /v1/tasks/11"
    assert data["field_sources"]["attachments"] == "GET /v1/tasks/11/attachments"
    entries = json.loads(
        (tmp_path / "maps" / "task_to_id_map.json").read_text(encoding="utf-8")
    )
    assert entries["tasks"]["Target task"][0]["task_id"] == 11
    assert fake_client.created_tasks == []
    assert fake_client.updated_tasks == []
