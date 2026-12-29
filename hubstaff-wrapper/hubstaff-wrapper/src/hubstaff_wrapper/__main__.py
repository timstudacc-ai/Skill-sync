"""Reader CLI: resolve one Hubstaff task and write its JSON snapshot."""

from __future__ import annotations

import argparse
import sys

from .errors import HubstaffError
from .reader import fetch_task_info


def build_parser() -> argparse.ArgumentParser:
    """Build the reader argument parser."""
    parser = argparse.ArgumentParser(
        prog="hubstaff-wrapper",
        description="Read a Hubstaff Tasks API v1 task into a JSON file",
    )
    parser.add_argument("task_display_name")
    parser.add_argument("--output", required=True)
    parser.add_argument("--project")
    parser.add_argument("--map-path")
    parser.add_argument("--timeout", type=int, default=30)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the reader; return 0 on success or 1 with an error on stderr."""
    args = build_parser().parse_args(argv)
    try:
        fetch_task_info(
            args.task_display_name,
            output_path=args.output,
            project_name=args.project,
            map_path=args.map_path,
            timeout=args.timeout,
        )
    except HubstaffError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
