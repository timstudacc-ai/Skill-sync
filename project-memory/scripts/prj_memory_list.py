import argparse
import sys
from pathlib import Path

from artifacts_lib import (
    TYPE_FOLDERS,
    collect,
    fail,
    parse_date,
    tokenize,
    warn,
)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        print(f"error: {message}", file=sys.stderr)
        raise SystemExit(1)


def parse_args(argv):
    parser = Parser(prog="prj_memory_list.py")
    parser.add_argument("--memory-folder", required=True)
    parser.add_argument("--type")
    parser.add_argument("--keywords")
    parser.add_argument("--date-range")
    return parser.parse_args(argv)


def parse_date_range(text):
    value = str(text).strip()
    if value.count(":") != 1:
        return None
    start_text, end_text = (part.strip() for part in value.split(":", 1))
    if not start_text and not end_text:
        return None
    start = parse_date(start_text) if start_text else None
    end = parse_date(end_text) if end_text else None
    if start_text and start is None:
        return None
    if end_text and end is None:
        return None
    if start is not None and end is not None and start > end:
        return None
    return start, end


def header_tokens(keywords):
    tokens = set()
    for keyword in keywords:
        tokens |= tokenize(keyword)
    return tokens


def main(argv=None):
    args = parse_args(argv)
    if args.type is not None and args.type not in TYPE_FOLDERS:
        fail(1, "type must be one of: " + ", ".join(TYPE_FOLDERS))
    range_start = None
    range_end = None
    if args.date_range is not None:
        parsed_range = parse_date_range(args.date_range)
        if parsed_range is None:
            fail(
                1,
                "--date-range must be START:END in YYYY-MM-DD "
                "(bounds inclusive, either side may be empty)",
            )
        range_start, range_end = parsed_range
    request_tokens = None
    if args.keywords is not None:
        request_tokens = tokenize(args.keywords)
        if not request_tokens:
            fail(1, f"no usable keyword tokens in {args.keywords!r}")
    root = Path(args.memory_folder).expanduser()
    if not root.is_dir():
        fail(1, f"memory folder does not exist: {root}")
    records, errors = collect(root, args.type)
    for error in errors:
        warn(error)
    matches = []
    for record in records:
        if range_start is not None and record["date"] < range_start:
            continue
        if range_end is not None and record["date"] > range_end:
            continue
        if request_tokens is not None and not (request_tokens & header_tokens(record["keywords"])):
            continue
        matches.append(record)
    if not matches:
        fail(2, "no artifacts matched the given filters")
    ordered = sorted(matches, key=lambda record: (record["date_str"], record["rel"]))
    for record in ordered:
        print(record["path"].resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
