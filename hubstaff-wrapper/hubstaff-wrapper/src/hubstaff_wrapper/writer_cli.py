from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from typing import Any

from .client import HubstaffClient
from .errors import HubstaffError, ValidationError
from .models import UNSET, Task, TaskPatch
from .service import HubstaffService


def _csv(value: str | None) -> tuple[str, ...] | None:
    if value is None:
        return None
    items = tuple(part.strip() for part in value.split(",") if part.strip())
    return items


def _parse_deadline(
    due_on: str | None, due_at: str | None
) -> dt.date | dt.datetime | None | Any:
    if due_on and due_at:
        raise ValidationError("Use either --due-on or --due-at, not both")
    if due_on:
        return dt.date.fromisoformat(due_on)
    if due_at:
        return dt.datetime.fromisoformat(due_at.replace("Z", "+00:00"))
    return UNSET


def _build_parser() -> argparse.ArgumentParser:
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
    create.add_argument("--subject", required=True)
    create.add_argument("--description")
    create.add_argument("--due-on")
    create.add_argument("--due-at")
    create.add_argument("--estimate-hours", type=float)
    create.add_argument("--project", required=True)
    create.add_argument("--list", required=True, dest="list_name")
    create.add_argument("--assignees")
    create.add_argument("--labels")
    create.add_argument("--followers")
    add_common(create)

    update = subparsers.add_parser("update")
    update.add_argument("task_display_name")
    update.add_argument("--project")
    update.add_argument("--subject")
    update.add_argument("--description")
    update.add_argument("--clear-description", action="store_true")
    update.add_argument("--due-on")
    update.add_argument("--due-at")
    update.add_argument("--clear-deadline", action="store_true")
    update.add_argument("--estimate-hours", type=float)
    update.add_argument("--clear-estimate-hours", action="store_true")
    update.add_argument("--assignees")
    update.add_argument("--clear-assignees", action="store_true")
    update.add_argument("--labels")
    update.add_argument("--clear-labels", action="store_true")
    update.add_argument("--followers", help="Unsupported by v1 task update")
    update.add_argument("--external-id", type=int)
    add_common(update)

    comment = subparsers.add_parser("comment")
    comment.add_argument("task_display_name")
    comment.add_argument("text")
    comment.add_argument("--project")
    add_common(comment)
    return parser


def _build_create(args: argparse.Namespace) -> Task:
    deadline = _parse_deadline(args.due_on, args.due_at)
    return Task(
        subject=args.subject,
        description=args.description if args.description is not None else UNSET,
        deadline=deadline,
        estimate_hours=(
            args.estimate_hours if args.estimate_hours is not None else UNSET
        ),
        project_name=args.project,
        list_name=args.list_name,
        assignees=(
            _csv(args.assignees) if args.assignees is not None else UNSET
        ),
        labels=_csv(args.labels) if args.labels is not None else UNSET,
        followers=_csv(args.followers) if args.followers is not None else UNSET,
    )


def _build_patch(args: argparse.Namespace) -> TaskPatch:
    if args.clear_description and args.description is not None:
        raise ValidationError("Use either --description or --clear-description")
    if args.clear_deadline:
        deadline: Any = None
    else:
        deadline = _parse_deadline(args.due_on, args.due_at)
    if (
        args.clear_estimate_hours
        and args.estimate_hours is not None
    ):
        raise ValidationError(
            "Use either --estimate-hours or --clear-estimate-hours"
        )
    if args.clear_assignees and args.assignees is not None:
        raise ValidationError("Use either --assignees or --clear-assignees")
    if args.clear_labels and args.labels is not None:
        raise ValidationError("Use either --labels or --clear-labels")
    return TaskPatch(
        subject=args.subject if args.subject is not None else UNSET,
        description=(
            None
            if args.clear_description
            else args.description
            if args.description is not None
            else UNSET
        ),
        deadline=deadline,
        estimate_hours=(
            None
            if args.clear_estimate_hours
            else args.estimate_hours
            if args.estimate_hours is not None
            else UNSET
        ),
        assignees=(
            None
            if args.clear_assignees
            else _csv(args.assignees)
            if args.assignees is not None
            else UNSET
        ),
        labels=(
            None
            if args.clear_labels
            else _csv(args.labels)
            if args.labels is not None
            else UNSET
        ),
        followers=_csv(args.followers) if args.followers is not None else UNSET,
        external_id=(
            args.external_id if args.external_id is not None else UNSET
        ),
    )


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    dry_run = not args.apply
    try:
        service = HubstaffService(
            HubstaffClient(timeout=args.timeout), map_path=args.map_path
        )
        if args.command == "create":
            result = service.create_task(_build_create(args), dry_run=dry_run)
        elif args.command == "update":
            result = service.update_task(
                args.task_display_name,
                _build_patch(args),
                project_name=args.project,
                dry_run=dry_run,
            )
        else:
            result = service.add_comment(
                args.task_display_name,
                args.text,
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
