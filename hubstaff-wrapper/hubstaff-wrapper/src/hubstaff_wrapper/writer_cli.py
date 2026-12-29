"""Writer CLI: strict JSON input, dry-run output, and gated task mutations.

Input files are validated before a service instance is built, so malformed
requests fail without touching the network. Without ``--apply`` every command
prints the resolved target and payload only.
"""

from __future__ import annotations

import argparse
import json
import sys

from .client import HubstaffClient
from .errors import HubstaffError
from .inputs import (
    load_comment_json,
    load_task_create_json,
    load_task_patch_json,
)
from .service import HubstaffService


def _build_parser() -> argparse.ArgumentParser:
    """Build the create/update/comment subcommand parser."""
    parser = argparse.ArgumentParser(
        prog="hubstaff-wrapper-writer",
        description="Create, update, and comment on Hubstaff Tasks API v1 tasks",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    def add_common(sub: argparse.ArgumentParser) -> None:
        sub.add_argument("--apply", action="store_true")
        sub.add_argument("--map-path")
        sub.add_argument("--timeout", type=int, default=30)

    create = subparsers.add_parser("create")
    create.add_argument("task_json")
    add_common(create)

    update = subparsers.add_parser("update")
    update.add_argument("task_display_name")
    update.add_argument("patch_json")
    update.add_argument("--project")
    add_common(update)

    comment = subparsers.add_parser("comment")
    comment.add_argument("task_display_name")
    comment.add_argument("comment_json")
    comment.add_argument("--project")
    add_common(comment)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run one writer subcommand; print result JSON or exit 1 on wrapper errors."""
    args = _build_parser().parse_args(argv)
    dry_run = not args.apply
    try:
        if args.command == "create":
            task = load_task_create_json(args.task_json)
        elif args.command == "update":
            patch = load_task_patch_json(args.patch_json)
        else:
            content = load_comment_json(args.comment_json)
        service = HubstaffService(
            HubstaffClient(timeout=args.timeout), map_path=args.map_path
        )
        if args.command == "create":
            result = service.create_task(task, dry_run=dry_run)
        elif args.command == "update":
            result = service.update_task(
                args.task_display_name,
                patch,
                project_name=args.project,
                dry_run=dry_run,
            )
        else:
            result = service.add_comment(
                args.task_display_name,
                content,
                project_name=args.project,
                dry_run=dry_run,
            )
    except (HubstaffError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
