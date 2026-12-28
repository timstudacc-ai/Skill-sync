"""Public API for the read-only Google Workspace wrapper."""

from .reading_docs.common import GwscliError
from .reading_docs.documents import parse_document, read_document
from .reading_docs.sheets import parse_spreadsheet, read_spreadsheet

__all__ = [
    "GwscliError",
    "parse_document",
    "parse_spreadsheet",
    "read_document",
    "read_spreadsheet",
]
