from __future__ import annotations

import datetime as dt
import json

import pytest

from hubstaff_wrapper.errors import ValidationError
from hubstaff_wrapper.inputs import (
    load_comment_json,
    load_task_create_json,
    load_task_patch_json,
)
from hubstaff_wrapper.models import UNSET


def _write(tmp_path, data):
    path = tmp_path / "input.json"
    if isinstance(data, str):
        path.write_text(data, encoding="utf-8")
    else:
        path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_load_create_json_full(tmp_path):
    path = _write(
        tmp_path,
        {
            "subject": "New task",
            "project": "Project A",
            "list": "Todo",
            "description": "Body",
            "due_on": "2026-02-01",
            "estimate_hours": 3,
            "assignees": ["Ann"],
            "labels": ["Bug"],
            "followers": ["Bob"],
        },
    )
    task = load_task_create_json(path)
    assert task.subject == "New task"
    assert task.project_name == "Project A"
    assert task.list_name == "Todo"
    assert task.description == "Body"
    assert task.deadline == dt.date(2026, 2, 1)
    assert task.estimate_hours == 3.0
    assert task.assignees == ("Ann",)
    assert task.labels == ("Bug",)
    assert task.followers == ("Bob",)


def test_load_create_json_minimal_and_null_optionals(tmp_path):
    path = _write(
        tmp_path,
        {
            "subject": "New task",
            "project": "Project A",
            "list": "Todo",
            "description": None,
            "due_on": None,
            "estimate_hours": None,
            "assignees": None,
            "labels": None,
            "followers": None,
        },
    )
    task = load_task_create_json(path)
    assert task.description is UNSET
    assert task.deadline is UNSET
    assert task.estimate_hours is UNSET
    assert task.assignees is UNSET
    assert task.labels is UNSET
    assert task.followers is UNSET


def test_load_create_json_due_at(tmp_path):
    path = _write(
        tmp_path,
        {
            "subject": "New task",
            "project": "Project A",
            "list": "Todo",
            "due_at": "2026-02-01T12:00:00Z",
        },
    )
    task = load_task_create_json(path)
    assert task.deadline == dt.datetime(
        2026, 2, 1, 12, 0, tzinfo=dt.timezone.utc
    )


@pytest.mark.parametrize(
    "payload",
    [
        {"project": "Project A", "list": "Todo"},
        {"subject": "Task", "list": "Todo"},
        {"subject": "Task", "project": "Project A"},
        {"subject": "Task", "project": "Project A", "list": "Todo", "extra": 1},
        {
            "subject": "Task",
            "project": "Project A",
            "list": "Todo",
            "due_on": "2026-02-01",
            "due_at": "2026-02-01T12:00:00Z",
        },
        {
            "subject": "Task",
            "project": "Project A",
            "list": "Todo",
            "due_at": "2026-02-01T12:00:00",
        },
        {
            "subject": "Task",
            "project": "Project A",
            "list": "Todo",
            "estimate_hours": -1,
        },
        {"subject": " ", "project": "Project A", "list": "Todo"},
        {
            "subject": "Task",
            "project": "Project A",
            "list": "Todo",
            "assignees": "Ann",
        },
    ],
)
def test_load_create_json_rejects_invalid(tmp_path, payload):
    path = _write(tmp_path, payload)
    with pytest.raises(ValidationError):
        load_task_create_json(path)


def test_load_create_json_rejects_bad_file(tmp_path):
    with pytest.raises(ValidationError):
        load_task_create_json(_write(tmp_path, "{bad json"))
    with pytest.raises(ValidationError):
        load_task_create_json(_write(tmp_path, ["not", "object"]))
    with pytest.raises(ValidationError):
        load_task_create_json(tmp_path / "missing.json")


def test_load_patch_json_applies_non_null_fields(tmp_path):
    path = _write(
        tmp_path,
        {
            "subject": "Renamed",
            "description": "Fresh",
            "due_at": "2026-03-01T09:00:00Z",
            "estimate_hours": 4,
            "assignees": ["Ann"],
            "labels": ["Bug"],
            "external_id": 42,
        },
    )
    patch = load_task_patch_json(path)
    assert patch.subject == "Renamed"
    assert patch.description == "Fresh"
    assert patch.deadline == dt.datetime(
        2026, 3, 1, 9, 0, tzinfo=dt.timezone.utc
    )
    assert patch.estimate_hours == 4.0
    assert patch.assignees == ("Ann",)
    assert patch.labels == ("Bug",)
    assert patch.external_id == 42


def test_load_patch_json_null_and_omitted_fields_are_unset(tmp_path):
    path = _write(
        tmp_path,
        {
            "subject": None,
            "description": None,
            "due_on": None,
            "estimate_hours": None,
            "assignees": None,
            "labels": None,
            "external_id": None,
        },
    )
    patch = load_task_patch_json(path)
    assert patch.subject is UNSET
    assert patch.description is UNSET
    assert patch.deadline is UNSET
    assert patch.estimate_hours is UNSET
    assert patch.assignees is UNSET
    assert patch.labels is UNSET
    assert patch.external_id is UNSET

    only_subject = load_task_patch_json(
        _write(tmp_path, {"subject": "Renamed"})
    )
    assert only_subject.subject == "Renamed"
    assert only_subject.description is UNSET
    assert only_subject.deadline is UNSET
    assert only_subject.assignees is UNSET
    assert only_subject.labels is UNSET
    assert only_subject.external_id is UNSET


@pytest.mark.parametrize(
    "payload",
    [
        {"followers": ["Bob"]},
        {"unknown": 1},
        {"due_on": "2026-03-01", "due_at": "2026-03-01T09:00:00Z"},
        {"due_on": "not-a-date"},
        {"due_at": "2026-03-01T09:00:00"},
        {"estimate_hours": -1},
        {"external_id": "42"},
        {"external_id": True},
        {"subject": " "},
        {"assignees": "Ann"},
    ],
)
def test_load_patch_json_rejects_invalid(tmp_path, payload):
    path = _write(tmp_path, payload)
    with pytest.raises(ValidationError):
        load_task_patch_json(path)


def test_load_comment_json_passes_plain_text(tmp_path):
    content = "Hello https://example.com\nSecond line"
    path = _write(tmp_path, {"content": content})
    assert load_comment_json(path) == content


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"content": ""},
        {"content": "   "},
        {"content": 1},
        {"content": "Hello", "extra": 1},
        {"content": "Hello", "attachments": ["file.pdf"]},
    ],
)
def test_load_comment_json_rejects_invalid(tmp_path, payload):
    path = _write(tmp_path, payload)
    with pytest.raises(ValidationError):
        load_comment_json(path)


def test_load_comment_json_rejects_attachments_with_explicit_error(tmp_path):
    path = _write(
        tmp_path,
        {"content": "Hello", "attachments": ["file.pdf"]},
    )
    with pytest.raises(ValidationError, match="attaching files"):
        load_comment_json(path)
