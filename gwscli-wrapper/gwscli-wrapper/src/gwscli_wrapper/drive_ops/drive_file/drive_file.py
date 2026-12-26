"""Immutable metadata for one Google Drive file."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DriveFile:
    """One Drive file resource returned by gwscli."""

    file_id: str
    title: str
    mime_type: str
    parent_id: str | None = None
    modified_time: str | None = None
    size_bytes: int | None = None
    view_url: str = ""


__all__ = ["DriveFile"]
