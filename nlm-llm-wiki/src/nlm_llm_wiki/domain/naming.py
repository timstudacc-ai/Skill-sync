"""Naming rules for Drive titles, folder names, and NotebookLM source types."""

from __future__ import annotations

from pathlib import Path

from .errors import UsageError
from .models import FileKind

LAYER_ROOT_TITLE = "nlm-llm-wiki"
MEMORY_BANK_DIR = "memory-bank"
ARTIFACTS_DIR = "artifacts"
HASH_MAP_DIR = ".nlm-llm-wiki"
HASH_MAP_FILENAME = "hashes.json"
PROJECT_PREFIX = "[PROJECT]"
MAPPING_SUFFIX = "_mapping.json"

MAX_PROJECT_NAME_LENGTH = 200


def validate_project_name(name: str) -> str:
    """Validate a project name before it is used as a folder and title.

    Args:
        name: Candidate project name from the CLI.

    Returns:
        The name unchanged when valid.

    Raises:
        UsageError: `project_name_invalid` for empty, padded, overly long,
            path-like, or control-character names.

    Note:
        The name becomes a Drive folder title and part of notebook titles, so
        path separators, `.`/`..`, and control characters are rejected to keep
        it from escaping the layer folder or corrupting titles.
    """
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
    """Return the exact title used to find or create the project notebook."""
    return f"{PROJECT_PREFIX}{name}"


def mapping_file_title(name: str) -> str:
    """Return the Drive title of the project's mapping JSON blob."""
    return f"{PROJECT_PREFIX}{name}{MAPPING_SUFFIX}"


def relative_path(root: Path, path: Path) -> str:
    """Return the POSIX relative path used as the Drive and source title.

    Forward slashes are forced so titles stay identical on non-POSIX hosts.
    """
    return Path(path).relative_to(Path(root)).as_posix()


def hash_map_path(local_root: Path) -> Path:
    """Return the canonical local content-hash state path for a project root."""
    return Path(local_root) / HASH_MAP_DIR / HASH_MAP_FILENAME


def is_project_memory_title(title: str) -> bool:
    """Return whether a source title belongs to the project-memory namespace.

    Used to ignore unrelated documentation sources in mapped notebooks; only
    titles under `memory-bank/` or `artifacts/` are wrapper-managed.
    """
    return title.startswith(f"{MEMORY_BANK_DIR}/") or title.startswith(
        f"{ARTIFACTS_DIR}/"
    )


def file_kind_for(path: str | Path) -> FileKind | None:
    """Classify a path by lowercase suffix; unsupported types return None."""
    suffix = Path(path).suffix.lower()
    if suffix == ".md":
        return FileKind.MARKDOWN
    if suffix == ".pdf":
        return FileKind.PDF
    return None


def source_type_for(kind: FileKind) -> str:
    """Return the `nlm source add --type` token for a supported file kind.

    Raises:
        ValueError: If the kind is not a supported `FileKind` member.
    """
    if kind is FileKind.MARKDOWN:
        return "doc"
    if kind is FileKind.PDF:
        return "pdf"
    raise ValueError(f"Unsupported file kind: {kind!r}")
