from __future__ import annotations

import datetime as dt

import pytest

from hubstaff_wrapper.errors import ValidationError
from hubstaff_wrapper.models import UNSET, Task, TaskPatch
from hubstaff_wrapper.renderer import TaskRenderer


def test_create_renders_full_payload_and_date_deadline():
    renderer = TaskRenderer()
    task = Task(
        subject="Task",
        description="Text",
        deadline=dt.date(2026, 1, 5),
        estimate_hours=2.5,
        assignees=("Ann",),
        labels=("Bug",),
        followers=("Bob",),
    )
    payload = renderer.render_create(
        task, assignee_ids=[1], label_ids=[2], follower_ids=[3]
    )
    assert payload == {
        "task": {
            "subject": "Task",
            "description": "Text",
            "due_on": "2026-01-05",
            "estimate_hours": 2.5,
            "assignee_ids": [1],
            "label_ids": [2],
            "follower_ids": [3],
        }
    }


def test_create_converts_aware_datetime_to_utc():
    renderer = TaskRenderer()
    deadline = dt.datetime(
        2026, 1, 5, 12, 0, tzinfo=dt.timezone(dt.timedelta(hours=2))
    )
    payload = renderer.render_create(Task(subject="T", deadline=deadline))
    assert payload["task"]["due_at"] == "2026-01-05T10:00:00Z"
    assert "due_on" not in payload["task"]


def test_create_rejects_naive_datetime_and_negative_hours():
    renderer = TaskRenderer()
    with pytest.raises(ValidationError):
        renderer.render_create(
            Task(subject="T", deadline=dt.datetime(2026, 1, 5, 10, 0))
        )
    with pytest.raises(ValidationError):
        renderer.render_create(Task(subject="T", estimate_hours=-1))
    with pytest.raises(ValidationError):
        renderer.render_create(Task(subject="   "))


def test_create_omits_unset_fields():
    renderer = TaskRenderer()
    assert renderer.render_create(Task(subject="T")) == {"task": {"subject": "T"}}


def test_update_emits_only_changed_fields_and_clears():
    renderer = TaskRenderer()
    current = {
        "id": 9,
        "subject": "Old",
        "description": "Same",
        "due_on": "2026-01-05",
        "due_at": None,
        "estimate_hours": 2.0,
        "assignee_ids": [1],
        "label_ids": [],
    }
    payload = renderer.render_update(
        TaskPatch(description="New", estimate_hours=None, assignees=None),
        current,
        assignee_ids=[],
    )
    assert payload == {
        "task": {
            "description": "New",
            "estimate_hours": None,
            "assignee_ids": [],
        }
    }
    unchanged = renderer.render_update(
        TaskPatch(description="Same", deadline=dt.date(2026, 1, 5)),
        current,
    )
    assert unchanged == {"task": {}}


def test_update_rejects_followers_and_clears_deadline():
    renderer = TaskRenderer()
    with pytest.raises(ValidationError):
        renderer.render_update(TaskPatch(followers=("A",)), {"id": 1})
    current = {"id": 1, "due_at": "2026-01-05T10:00:00Z"}
    payload = renderer.render_update(TaskPatch(deadline=None), current)
    assert payload == {"task": {"due_on": None, "due_at": None}}


def test_update_emits_external_id_and_renamed_subject():
    renderer = TaskRenderer()
    payload = renderer.render_update(
        TaskPatch(subject="New", external_id=42), {"id": 1, "subject": "Old"}
    )
    assert payload == {"task": {"subject": "New", "external_id": 42}}


def test_render_comment():
    assert TaskRenderer().render_comment(" hi ") == {"comment": {"content": " hi "}}
    with pytest.raises(ValidationError):
        TaskRenderer().render_comment("")


def test_unset_sentinel_is_distinct_from_none():
    patch = TaskPatch(description=None, deadline=UNSET)
    assert patch.description is None
    assert patch.deadline is UNSET
