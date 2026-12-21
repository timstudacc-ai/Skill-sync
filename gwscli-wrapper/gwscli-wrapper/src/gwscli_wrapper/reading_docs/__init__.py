"""Read-only Docs/Sheets parsing and fetching."""

from .common import GwscliError, run_gwscli_json
from .documents import parse_document, read_document
from .sheets import parse_spreadsheet, read_spreadsheet

__all__ = [
    "GwscliError",
    "parse_document",
    "parse_spreadsheet",
    "read_document",
    "read_spreadsheet",
    "run_gwscli_json",
]
