import calendar
import re
import sys
from datetime import date, timedelta
from pathlib import Path

import yaml

TYPE_FOLDERS = {
    "bug-report": "bug-reports",
    "plan": "plans",
    "document": "documents",
    "note": "others",
}
FOLDER_TYPES = {folder: token for token, folder in TYPE_FOLDERS.items()}
FOLDERS = tuple(TYPE_FOLDERS.values())
FILENAME_RE = re.compile(
    r"^(?P<date>\d{4}-\d{2}-\d{2})-(?P<slug>[a-z0-9][a-z0-9-]*)\.md$"
)
HEADER_KEYS = ("type", "keywords")
MAX_KEYWORDS = 8
MAX_SLUG = 70


def normalize(text):
    return " ".join(str(text).lower().split())


def tokenize(text):
    return {token for token in re.split(r"[^a-z0-9]+", normalize(text)) if len(token) >= 2}


def slugify(title):
    text = re.sub(r"[^a-z0-9]+", "-", str(title).lower()).strip("-")
    if len(text) > MAX_SLUG:
        text = text[:MAX_SLUG].rstrip("-")
    return text


def split_filename(path):
    match = FILENAME_RE.match(Path(path).name)
    if not match:
        return None
    if parse_date(match.group("date")) is None:
        return None
    return match.group("date"), match.group("slug")


def display_name(slug):
    return slug.replace("-", " ")


def parse_date(text):
    candidate = str(text).strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", candidate):
        return None
    try:
        return date.fromisoformat(candidate)
    except ValueError:
        return None


def scan(root, type_filter=None):
    if type_filter is not None and type_filter not in TYPE_FOLDERS:
        raise ValueError(f"unknown type: {type_filter}")
    root = Path(root)
    folders = (TYPE_FOLDERS[type_filter],) if type_filter else FOLDERS
    found = []
    for folder in folders:
        base = root / folder
        if not base.is_dir():
            continue
        for entry in sorted(base.iterdir()):
            if not entry.is_file():
                continue
            parts = split_filename(entry)
            if parts is None:
                continue
            date_str, slug = parts
            found.append(
                {
                    "path": entry,
                    "rel": f"{folder}/{entry.name}",
                    "date": parse_date(date_str),
                    "date_str": date_str,
                    "slug": slug,
                    "name": display_name(slug),
                    "folder": folder,
                    "type": FOLDER_TYPES[folder],
                }
            )
    return found


def validate_header(header):
    if not isinstance(header, dict):
        return ["header is not a mapping"]
    errors = []
    unknown = sorted(set(header) - set(HEADER_KEYS))
    if unknown:
        errors.append("unknown header key(s): " + ", ".join(unknown))
    for key in HEADER_KEYS:
        if key not in header:
            errors.append(f"missing header key: {key}")
    if "type" in header and header["type"] not in TYPE_FOLDERS:
        errors.append(f"invalid type: {header['type']!r}")
    if "keywords" in header:
        keywords = header["keywords"]
        if not isinstance(keywords, list) or not all(isinstance(k, str) for k in keywords):
            errors.append("keywords must be a list of strings")
        elif not keywords:
            errors.append("keywords must not be empty")
        elif len(keywords) > MAX_KEYWORDS:
            errors.append(f"too many keywords ({len(keywords)} > {MAX_KEYWORDS})")
        else:
            for keyword in keywords:
                if not keyword.strip():
                    errors.append("keyword must not be empty")
                elif "," in keyword:
                    errors.append(f"keyword contains a comma: {keyword!r}")
    return errors


def read_header(path):
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        return None, None, [f"cannot read file: {exc}"]
    lines = text.splitlines()
    if not lines or lines[0] != "---":
        return None, text, ["missing YAML header"]
    end = None
    for index in range(1, len(lines)):
        if lines[index] == "---":
            end = index
            break
    if end is None:
        return None, text, ["unterminated YAML header"]
    body = "\n".join(lines[end + 1 :])
    try:
        header = yaml.safe_load("\n".join(lines[1:end]))
    except yaml.YAMLError as exc:
        return None, body, [f"invalid YAML: {exc}"]
    errors = validate_header(header)
    if errors:
        return None, body, errors
    return header, body, []


def strip_header(text):
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].rstrip("\r\n") != "---":
        return text
    for index in range(1, len(lines)):
        if lines[index].rstrip("\r\n") == "---":
            return "".join(lines[index + 1 :])
    return text


def render_header(type_token, keywords):
    payload = {"type": type_token, "keywords": list(keywords)}
    dumped = yaml.safe_dump(
        payload,
        sort_keys=False,
        default_flow_style=None,
        allow_unicode=True,
        width=1000,
    )
    return "---\n" + dumped + "---\n"


def write_artifact(root, type_token, date_str, slug, header, body, allow_replace=False):
    if type_token not in TYPE_FOLDERS:
        raise ValueError(f"unknown type: {type_token}")
    payload = dict(header or {})
    payload["type"] = type_token
    errors = validate_header(payload)
    if errors:
        raise ValueError("; ".join(errors))
    folder = Path(root) / TYPE_FOLDERS[type_token]
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{date_str}-{slug}.md"
    if target.exists() and not allow_replace:
        raise FileExistsError(str(target))
    text = body if body.endswith("\n") else body + "\n"
    target.write_text(render_header(type_token, payload["keywords"]) + text, encoding="utf-8")
    return target


def collect(root, type_filter=None):
    records = []
    errors = []
    for candidate in scan(root, type_filter):
        header, _body, header_errors = read_header(candidate["path"])
        if header_errors:
            errors.append(f"{candidate['rel']}: {header_errors[0]}")
            continue
        if TYPE_FOLDERS[header["type"]] != candidate["folder"]:
            errors.append(
                f"{candidate['rel']}: type '{header['type']}' does not belong in {candidate['folder']}/"
            )
            continue
        record = dict(candidate)
        record["keywords"] = list(header["keywords"])
        records.append(record)
    return records, errors


def render_index(records):
    ordered = sorted(records, key=lambda record: (record["date_str"], record["slug"]))
    lines = [
        "# Artifacts",
        "",
        "| Date | Name | Keywords | File |",
        "| --- | --- | --- | --- |",
    ]
    for record in ordered:
        lines.append(
            f"| {record['date_str']} | {record['name']} | "
            f"{', '.join(record['keywords'])} | {record['rel']} |"
        )
    return "\n".join(lines) + "\n"


def write_index(root, records):
    target = Path(root) / "INDEX.md"
    target.write_text(render_index(records), encoding="utf-8")
    return target


def _days_in_month(year, month):
    return calendar.monthrange(year, month)[1]


def _shift_months(value, months):
    index = value.month - 1 - months
    year = value.year + index // 12
    month = index % 12 + 1
    day = min(value.day, _days_in_month(year, month))
    return date(year, month, day)


def parse_age(text, reference):
    match = re.fullmatch(r"\s*(\d+)\s*([dmy])\s*", str(text).lower())
    if not match:
        return None
    amount = int(match.group(1))
    unit = match.group(2)
    if unit == "d":
        return reference - timedelta(days=amount)
    if unit == "m":
        return _shift_months(reference, amount)
    return _shift_months(reference, 12 * amount)


def fail(code, message):
    print(message, file=sys.stderr)
    raise SystemExit(code)


def warn(message):
    print(f"warning: {message}", file=sys.stderr)


def note(message):
    print(message, file=sys.stderr)
