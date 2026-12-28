"""Public API for the read-only Google Workspace wrapper."""

from .reading_docs.common import GwscliError
from .reading_docs.documents import (
    extract_document_links,
    parse_document,
    parse_document_links,
    read_document,
    read_document_raw,
)
from .reading_docs.sheets import parse_spreadsheet, read_spreadsheet

__all__ = [
    "GwscliError",
    "extract_document_links",
    "parse_document",
    "parse_document_links",
    "parse_spreadsheet",
    "read_document",
    "read_document_raw",
    "read_spreadsheet",
]
