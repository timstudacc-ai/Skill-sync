"""Read-only Docs/Sheets parsing and fetching."""

from .common import GwscliError, run_gwscli_json
from .documents import (
    extract_document_links,
    parse_document,
    parse_document_links,
    read_document,
    read_document_raw,
)
from .sheets import parse_spreadsheet, read_spreadsheet

__all__ = [
    "GwscliError",
    "extract_document_links",
    "parse_document",
    "parse_document_links",
    "parse_spreadsheet",
    "read_document",
    "read_document_raw",
    "read_spreadsheet",
    "run_gwscli_json",
]
