from __future__ import annotations

from pathlib import Path

from .errors import UsageError
from .models import FileKind

LAYER_ROOT_TITLE = "nlm-llm-wiki"
MEMORY_BANK_DIR = "memory-bank"
ARTIFACTS_DIR = "artifacts"
PROJECT_PREFIX = "[PROJECT]"
MAPPING_SUFFIX = "_mapping.json"

MAX_PROJECT_NAME_LENGTH = 200


def validate_project_name(name: str) -> str:
    if not isinstance(name, str) or not name.strip():
        raise UsageError(
            "project name must be a non-empty string.",
            code="project_name_invalid",
        )
    if name != name.strip():
        raise UsageError(
            "project name must not have leading or trailing whitespace.",
            code="project_name_invalid",
        )
    if len(name) > MAX_PROJECT_NAME_LENGTH:
        raise UsageError(
            f"project name must be at most {MAX_PROJECT_NAME_LENGTH} characters.",
            code="project_name_invalid",
        )
    if name in (".", ".."):
        raise UsageError(
            "project name must not be '.' or '..'.",
            code="project_name_invalid",
        )
    for character in name:
        if (
            character in ("/", "\\", "\x00")
            or ord(character) < 32
            or ord(character) == 127
        ):
            raise UsageError(
                "project name contains an unsupported character.",
                code="project_name_invalid",
            )
    return name


def project_notebook_title(name: str) -> str:
    return f"{PROJECT_PREFIX}{name}"


def mapping_file_title(name: str) -> str:
    return f"{PROJECT_PREFIX}{name}{MAPPING_SUFFIX}"


def relative_path(root: Path, path: Path) -> str:
    return Path(path).relative_to(Path(root)).as_posix()


def is_project_memory_title(title: str) -> bool:
    return title.startswith(f"{MEMORY_BANK_DIR}/") or title.startswith(
        f"{ARTIFACTS_DIR}/"
    )


def file_kind_for(path: str | Path) -> FileKind | None:
    suffix = Path(path).suffix.lower()
    if suffix == ".md":
        return FileKind.MARKDOWN
    if suffix == ".pdf":
        return FileKind.PDF
    return None


def source_type_for(kind: FileKind) -> str:
    if kind is FileKind.MARKDOWN:
        return "doc"
    if kind is FileKind.PDF:
        return "pdf"
    raise ValueError(f"Unsupported file kind: {kind!r}")
