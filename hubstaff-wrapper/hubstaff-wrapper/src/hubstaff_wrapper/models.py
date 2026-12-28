from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Any


class _UnsetType:
    def __repr__(self) -> str:
        return "UNSET"

    def __bool__(self) -> bool:
        return False


UNSET: Any = _UnsetType()


def _names(value: Any) -> Any:
    if value is UNSET or value is None:
        return value
    if isinstance(value, str):
        return (value,)
    return tuple(value)


@dataclass(frozen=True)
class Task:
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
