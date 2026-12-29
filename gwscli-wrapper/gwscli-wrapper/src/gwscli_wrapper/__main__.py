"""Command-line interface for the read-only gwscli wrapper."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from . import GwscliError, read_document, read_spreadsheet


def main(argv: Sequence[str] | None = None) -> int:
    """Run the read-only CLI; return 0 on success or 1 on read/write errors.

    Docs-only flags are rejected for Sheets before any subprocess call. With
    ``--output`` the Markdown is written atomically through a text write and the
    destination is reported on stderr; otherwise stdout receives the result.
    """
    parser = argparse.ArgumentParser(prog="gwscli_wrapper")
    parser.add_argument("--document-type", choices=("docs", "sheets"), required=True)
    parser.add_argument(
        "--document-id",
        "--spreadsheet-id",
        dest="resource_id",
        required=True,
        help="ID of the Google Doc or spreadsheet",
    )
    parser.add_argument("--range", help="optional Sheets range, such as 'Sheet1!A1:C9'")
    parser.add_argument(
        "--include-comments",
        action="store_true",
        help=(
            "include Google Docs comments in the Markdown output "
            "(docs only; read-only)"
        ),
    )
    parser.add_argument(
        "--include-suggestions",
        action="store_true",
        help=(
            "include Google Docs suggestions in the Markdown output "
            "(docs only; read-only)"
        ),
    )
    parser.add_argument("--timeout", type=float, default=30)
    parser.add_argument("-o", "--output", "--output-file", dest="output")
    args = parser.parse_args(argv)

    if args.document_type == "docs" and args.range is not None:
        parser.error("--range is only valid when --document-type is sheets")
    if args.document_type == "sheets" and (
        args.include_comments or args.include_suggestions
    ):
        parser.error(
            "--include-comments and --include-suggestions are only valid "
            "when --document-type is docs"
        )

    try:
        if args.document_type == "docs":
            if args.include_comments or args.include_suggestions:
                output_text = read_document(
                    args.resource_id,
                    include_comments=args.include_comments,
                    include_suggestions=args.include_suggestions,
                    timeout=args.timeout,
                )
            else:
                output_text = read_document(args.resource_id, timeout=args.timeout)
            output_kind = "Markdown"
        else:
            output_text = read_spreadsheet(
                args.resource_id, range_name=args.range, timeout=args.timeout
            )
            output_kind = "Markdown"
    except GwscliError as error:
        print(str(error), file=sys.stderr)
        return 1

    if args.output:
        try:
            Path(args.output).write_text(output_text + "\n", encoding="utf-8")
        except OSError as error:
            print(f"Unable to write {output_kind} output: {error}", file=sys.stderr)
            return 1
        print(f"{output_kind} written to {args.output}", file=sys.stderr)
    else:
        print(output_text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
