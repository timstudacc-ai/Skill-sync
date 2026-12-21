import argparse
import re
import sys
from pathlib import Path

from artifacts_lib import (
    FOLDER_TYPES,
    TYPE_FOLDERS,
    collect,
    fail,
    parse_date,
    slugify,
    strip_header,
    warn,
    write_artifact,
    write_index,
)

NAME_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})(?:\s+(.*))?$")


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        print(f"error: {message}", file=sys.stderr)
        raise SystemExit(1)


def parse_args(argv):
    parser = Parser(prog="prj_memory_save.py")
    parser.add_argument("--memory-folder", required=True)
    parser.add_argument("--type", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--keywords", required=True)
    parser.add_argument("--file", required=True)
    parser.add_argument("--replace", action="store_true")
    return parser.parse_args(argv)


def parse_name(value):
    match = NAME_RE.match(value.strip())
    if not match:
        fail(1, 'name must start with YYYY-MM-DD, e.g. "2026-12-20 Feature A"')
    date_str = match.group(1)
    if parse_date(date_str) is None:
        fail(1, f"invalid calendar date in name: {date_str}")
    title = (match.group(2) or "").strip()
    if not title:
        fail(1, 'name must include a title after the date, e.g. "2026-12-20 Feature A"')
    return date_str, title


def parse_keywords(value):
    keywords = []
    for token in re.split(r"[,\s]+", value.lower()):
        if token and token not in keywords:
            keywords.append(token)
    if not keywords:
        fail(1, "at least one keyword is required")
    if len(keywords) > 8:
        warn(f"{len(keywords)} keywords given; keep 2-5 for reliable retrieval")
    return keywords


def read_draft(source):
    if source == "-":
        return None, sys.stdin.read()
    path = Path(source).expanduser()
    if not path.is_file():
        fail(1, f"draft not found: {path}")
    try:
        return path, path.read_text(encoding="utf-8")
    except OSError as exc:
        fail(1, f"cannot read draft: {exc}")


def main(argv=None):
    args = parse_args(argv)
    root = Path(args.memory_folder).expanduser()
    if not root.is_dir():
        fail(1, f"memory folder does not exist: {root}")
    if args.type not in TYPE_FOLDERS:
        fail(1, "type must be one of: " + ", ".join(TYPE_FOLDERS))
    date_str, title = parse_name(args.name)
    keywords = parse_keywords(args.keywords)
    source, raw = read_draft(args.file)
    body = strip_header(raw).strip("\n")
    if not body.strip():
        fail(1, "draft body is empty after removing the header")
    slug = slugify(title)
    if not slug:
        fail(1, f"cannot derive a filename slug from title: {title!r}")
    target = root / TYPE_FOLDERS[args.type] / f"{date_str}-{slug}.md"
    if target.exists() and not args.replace:
        fail(3, f"artifact already exists: {target} (pass --replace to overwrite)")
    if source is not None:
        try:
            rel = source.resolve().relative_to(root.resolve())
        except (OSError, ValueError):
            rel = None
        if rel is not None and rel.parts and rel.parts[0] in FOLDER_TYPES:
            fail(
                3,
                f"source is already inside the store ({rel}); "
                "save a draft from .staging/ or elsewhere",
            )
    header = {"type": args.type, "keywords": keywords}
    try:
        written = write_artifact(
            root, args.type, date_str, slug, header, body, allow_replace=args.replace
        )
    except FileExistsError:
        fail(3, f"artifact already exists: {target} (pass --replace to overwrite)")
    except ValueError as exc:
        fail(1, str(exc))
    if source is not None:
        staging = root / ".staging"
        try:
            in_staging = source.resolve().is_relative_to(staging.resolve())
        except OSError:
            in_staging = False
        if in_staging:
            try:
                source.unlink()
            except OSError as exc:
                warn(f"could not remove draft: {exc}")
            staging.mkdir(exist_ok=True)
            gitignore = staging / ".gitignore"
            if not gitignore.exists():
                gitignore.write_text("*\n!.gitignore\n", encoding="utf-8")
    records, errors = collect(root, None)
    for error in errors:
        warn(error)
    write_index(root, records)
    try:
        shown = written.relative_to(Path.cwd())
    except ValueError:
        shown = written
    print(shown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
