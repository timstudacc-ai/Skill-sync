"""Immutable request models for task creation and updates.

The ``UNSET`` sentinel distinguishes an omitted argument from an explicit
``None``. Updates rely on that distinction: omitted fields preserve the
current task value, while explicit ``None`` clears a field.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Any


class _UnsetType:
    """Sentinel type for fields that were not supplied by the caller."""

    def __repr__(self) -> str:
        return "UNSET"

    def __bool__(self) -> bool:
        return False


UNSET: Any = _UnsetType()


def _names(value: Any) -> Any:
    """Normalize a single name to a tuple while preserving UNSET/None."""
    if value is UNSET or value is None:
        return value
    if isinstance(value, str):
        return (value,)
    return tuple(value)


@dataclass(frozen=True)
class Task:
    """Fields for creating a task; names are resolved by the service layer.

    Strings in ``assignees``, ``labels``, and ``followers`` are wrapped into
    single-item tuples so callers may pass either form.
    """

    subject: str
    description: Any = UNSET
    deadline: dt.date | dt.datetime | None | Any = UNSET
    estimate_hours: float | None | Any = UNSET
    project_name: str | Any = UNSET
    list_name: str | Any = UNSET
    assignees: tuple[str, ...] | None | Any = UNSET
    labels: tuple[str, ...] | None | Any = UNSET
    followers: tuple[str, ...] | None | Any = UNSET

    def __post_init__(self) -> None:
        for field_name in ("assignees", "labels", "followers"):
            object.__setattr__(self, field_name, _names(getattr(self, field_name)))


@dataclass(frozen=True)
class TaskPatch:
    """Partial task update; only fields set away from ``UNSET`` are compared.

    An explicit ``None`` requests clearing that field where the v1 API allows
    it. Follower changes are unsupported by v1 and are rejected at render time.
    """

    subject: str | Any = UNSET
    description: str | None | Any = UNSET
    deadline: dt.date | dt.datetime | None | Any = UNSET
    estimate_hours: float | None | Any = UNSET
    assignees: tuple[str, ...] | None | Any = UNSET
    labels: tuple[str, ...] | None | Any = UNSET
    followers: tuple[str, ...] | None | Any = UNSET
    external_id: int | None | Any = UNSET

    def __post_init__(self) -> None:
        for field_name in ("assignees", "labels", "followers"):
            object.__setattr__(self, field_name, _names(getattr(self, field_name)))
