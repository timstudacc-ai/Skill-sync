"""Formatted writer session (DocumentSession lifecycle)."""

from .document_writer import (
    DocumentSession,
    _content_drift,
    _fetch_resource,
    _orphaned_comments,
    _resolve_regen_point,
    _resolve_tab_resource,
    main,
)

__all__ = [
    "DocumentSession",
    "_content_drift",
    "_fetch_resource",
    "_orphaned_comments",
    "_resolve_regen_point",
    "_resolve_tab_resource",
    "main",
]
