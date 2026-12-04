"""Public API for the read-only Google Workspace wrapper."""

from .common import GwscliError
from .documents import parse_document, read_document
from .sheets import parse_spreadsheet, read_spreadsheet

__all__ = [
    "GwscliError",
    "parse_document",
    "parse_spreadsheet",
    "read_document",
    "read_spreadsheet",
]
