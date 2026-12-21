import argparse
import sys
from datetime import date
from pathlib import Path

from artifacts_lib import (
    TYPE_FOLDERS,
    collect,
    fail,
    note,
    normalize,
    parse_age,
    tokenize,
    warn,
    write_index,
)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        print(f"error: {message}", file=sys.stderr)
        raise SystemExit(1)


def parse_args(argv):
    parser = Parser(prog="prj_memory_cleanup.py")
    parser.add_argument("--memory-folder", required=True)
    parser.add_argument("--older-than")
    parser.add_argument("--type")
    parser.add_argument("--match")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--yes", action="store_true")
    parser.add_argument("--reindex", action="store_true")
    return parser.parse_args(argv)


def keyword_tokens(record):
    stored = set()
    for keyword in record["keywords"]:
        stored |= tokenize(keyword)
    return stored


def matches(record, text):
    needle = normalize(text)
    if not needle:
        return False
    if needle in normalize(record["name"]):
        return True
    return bool(tokenize(needle) & keyword_tokens(record))


def likely_replaced(records, selected_paths):
    groups = {}
    for record in records:
        groups.setdefault(record["type"], []).append(record)
    pairs = []
    for group in groups.values():
        for older in group:
            if older["path"] in selected_paths:
                continue
            for newer in sorted(group, key=lambda r: r["date"], reverse=True):
                if newer["date"] <= older["date"]:
                    continue
                if newer["path"] in selected_paths:
                    continue
                if keyword_tokens(older) & keyword_tokens(newer):
                    pairs.append((older, newer))
                    break
    return pairs


def print_report(selected, pairs):
    if selected:
        print("selected for deletion:")
        for record in selected:
            print(f"  {record['rel']}  ({record['date_str']} {record['name']})")
    else:
        print("selected for deletion: none")
    if pairs:
        print("likely replaced (never deleted automatically):")
        for older, newer in pairs:
            print(f"  {older['rel']} -> newer {newer['rel']}")


def main(argv=None):
    args = parse_args(argv)
    if args.type is not None and args.type not in TYPE_FOLDERS:
        fail(1, "type must be one of: " + ", ".join(TYPE_FOLDERS))
    cutoff = None
    if args.older_than is not None:
        cutoff = parse_age(args.older_than, date.today())
        if cutoff is None:
            fail(1, f"--older-than must look like 90d, 6m, or 1y: {args.older_than}")
    root = Path(args.memory_folder).expanduser()
    if not root.is_dir():
        fail(1, f"memory folder does not exist: {root}")
    explicit = any(
        selector is not None for selector in (args.older_than, args.type, args.match)
    )
    if args.apply and not explicit:
        fail(
            1,
            "--apply needs at least one explicit selector: "
            "--older-than, --type, or --match",
        )
    records, errors = collect(root, args.type)
    for error in errors:
        warn(error)
    selected = []
    for record in records:
        if cutoff is not None and record["date"] > cutoff:
            continue
        if args.match is not None and not matches(record, args.match):
            continue
        selected.append(record)
    pairs = likely_replaced(records, {record["path"] for record in selected})
    print_report(selected, pairs)
    if args.apply:
        if not args.yes:
            note("dry run: pass --yes with --apply to delete the selected files")
            return 0
        removed = 0
        for record in selected:
            try:
                record["path"].unlink()
                removed += 1
            except OSError as exc:
                warn(f"could not delete {record['rel']}: {exc}")
        records, errors = collect(root, args.type)
        for error in errors:
            warn(error)
        write_index(root, records)
        print(f"deleted {removed} artifact(s); index regenerated")
        return 0
    if args.reindex:
        write_index(root, records)
        print("index regenerated; nothing deleted")
        return 0
    note("dry run: nothing deleted; pass --apply --yes to delete the selected files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
