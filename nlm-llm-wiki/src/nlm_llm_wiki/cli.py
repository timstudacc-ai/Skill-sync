from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any

from gwscli_wrapper.drive_ops import DriveOperations

from .commands.init import InitOperation
from .commands.insert import InsertOperation
from .commands.update import UpdateOperation
from .context import create_context
from .domain.errors import (
    AuthenticationError,
    ExternalToolError,
    ItemError,
    LocalInputError,
    NlmWikiError,
    RemoteStateError,
    UsageError,
)
from .domain.naming import validate_project_name
from .notebooks.nlm_client import NlmClient
from .preflight import PreflightChecker
from .reporting import OperationReport

_LOGGER = logging.getLogger("nlm_llm_wiki")


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        self.exit(1, f"{self.prog}: error: {message}\n")


def _configure_logging() -> None:
    if _LOGGER.handlers:
        return
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    _LOGGER.addHandler(handler)
    _LOGGER.setLevel(logging.INFO)
    _LOGGER.propagate = False


def _build_parser(operation: str) -> _ArgumentParser:
    parser = _ArgumentParser(prog=f"nlm_llm_wiki_{operation}")
    parser.add_argument("--local_path", required=True)
    parser.add_argument("--project_name", required=True)
    if operation == "init":
        parser.add_argument("--override", action="store_true")
    elif operation == "update":
        parser.add_argument("--prune", action="store_true")
    elif operation == "insert":
        parser.add_argument("--notebook_id", required=True)
    return parser


def _parse_args(
    operation: str,
    argv: list[str] | None,
) -> argparse.Namespace:
    parser = _build_parser(operation)
    args = parser.parse_args(argv)
    local_path = Path(args.local_path).expanduser()
    if not local_path.is_absolute():
        local_path = local_path.resolve()
    args.local_path = local_path
    return args


def _print_report(report: OperationReport) -> None:
    sys.stdout.write(
        json.dumps(report.to_dict(), indent=2, ensure_ascii=False) + "\n"
    )


def _exit_code_for_error(error: NlmWikiError) -> int:
    if isinstance(error, (UsageError, LocalInputError)):
        return 1
    if isinstance(error, RemoteStateError):
        return 2
    if isinstance(error, (AuthenticationError, ExternalToolError)):
        return 3
    if isinstance(error, ItemError):
        return 4
    return 3


def _record_fatal_error(report: OperationReport, error: NlmWikiError) -> None:
    details = error.details
    path = details.get("path")
    notebook_id = details.get("notebook_id")
    report.add_error(
        code=error.code or "nlm_wiki_error",
        message=error.message,
        path=path if isinstance(path, str) else None,
        notebook_id=notebook_id if isinstance(notebook_id, str) else None,
    )
    report.set_status("error")


def _run(operation: str, argv: list[str] | None) -> int:
    _configure_logging()
    args = _parse_args(operation, argv)
    report = OperationReport(operation, args.project_name)
    try:
        validate_project_name(args.project_name)
        if operation == "insert":
            if not isinstance(args.notebook_id, str) or not args.notebook_id.strip():
                raise UsageError(
                    "notebook ID must be a non-empty string.",
                    code="notebook_id_invalid",
                )
        drive = DriveOperations()
        nlm = NlmClient()
        PreflightChecker(drive, nlm).check()
        context = create_context(report, drive=drive, nlm=nlm)
        if operation == "init":
            result = InitOperation(context).run(
                args.local_path,
                args.project_name,
                override=args.override,
            )
        elif operation == "update":
            result = UpdateOperation(context).run(
                args.local_path,
                args.project_name,
                prune=args.prune,
            )
        else:
            result = InsertOperation(context).run(
                args.local_path,
                args.project_name,
                args.notebook_id,
            )
    except NlmWikiError as error:
        _LOGGER.error(
            "%s: [%s] %s", operation, error.code, error.message
        )
        _record_fatal_error(report, error)
        _print_report(report)
        return _exit_code_for_error(error)
    except Exception as error:
        message = f"Unexpected failure: {error}"
        _LOGGER.error("%s: [internal_error] %s", operation, message)
        report.add_error(
            code="internal_error",
            message=message,
        )
        report.set_status("error")
        _print_report(report)
        return 3
    _print_report(result)
    if result.has_errors:
        _LOGGER.warning(
            "%s: completed with partial errors", operation
        )
        return 4
    _LOGGER.info(
        "%s: completed with status %s", operation, result.status
    )
    return 0


def main_init(argv: list[str] | None = None) -> int:
    return _run("init", argv)


def main_update(argv: list[str] | None = None) -> int:
    return _run("update", argv)


def main_insert(argv: list[str] | None = None) -> int:
    return _run("insert", argv)


__all__ = ["main_init", "main_insert", "main_update"]
