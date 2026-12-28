"""Command-line interface for the read-only gwscli wrapper."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from . import (
    GwscliError,
    extract_document_links,
    read_document,
    read_document_raw,
    read_spreadsheet,
)


def main(argv: Sequence[str] | None = None) -> int:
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
    parser.add_argument(
        "--links-json",
        action="store_true",
        help="write extracted Docs links as JSON (docs only)",
    )
    parser.add_argument(
        "--raw-json",
        action="store_true",
        help="write the raw Docs JSON (docs only)",
    )
    parser.add_argument("--timeout", type=float, default=30)
    parser.add_argument("-o", "--output", "--output-file", dest="output")
    args = parser.parse_args(argv)

    if args.document_type == "docs" and args.range is not None:
        parser.error("--range is only valid when --document-type is sheets")
    if args.links_json and args.raw_json:
        parser.error("--links-json and --raw-json cannot be used together")
    if args.document_type == "sheets" and (
        args.include_comments
        or args.include_suggestions
        or args.links_json
        or args.raw_json
    ):
        parser.error(
            "--include-comments, --include-suggestions, --links-json, and "
            "--raw-json are only valid when --document-type is docs"
        )

    try:
        if args.document_type == "docs" and args.links_json:
            output_text = json.dumps(
                extract_document_links(args.resource_id, timeout=args.timeout),
                indent=2,
            )
            output_kind = "JSON"
        elif args.document_type == "docs" and args.raw_json:
            output_text = json.dumps(
                read_document_raw(
                    args.resource_id,
                    include_comments=args.include_comments,
                    include_suggestions=args.include_suggestions,
                    timeout=args.timeout,
                ),
                indent=2,
            )
            output_kind = "JSON"
        elif args.document_type == "docs":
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
