"""Drive upload gateway (ImageLoader service)."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..cli_runner import auth_guidance, is_auth_message
from ..reading_docs import GwscliError, run_gwscli_json

_MIME_BY_EXTENSION = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
}


class ImageLoader:
    """Uploads one local image to Drive and returns the raw File payload."""

    def __init__(self, timeout: float, executable: str | None = None) -> None:
        self._timeout = timeout
        self._executable = executable

    def load(self, path: str, name: str) -> Mapping[str, Any]:
        """Upload one local image to Drive without converting it to a Google type.

        Conversion is disabled so the Drive file stays a binary image that
        Docs can fetch by a direct download URL.
        """
        mime = _mime_for_path(path)
        payload = _run(
            [
                "drive",
                "create_file",
                "--title",
                name,
                "--filePath",
                path,
                "--contentMimeType",
                mime,
                "--disableConversionToGoogleType",
            ],
            operation="Drive upload",
            timeout=self._timeout,
            executable=self._executable,
        )
        if not isinstance(payload, Mapping) or payload.get("isError"):
            raise GwscliError(f"gwscli Drive upload reported an error: {payload!r}.")
        return payload


def _mime_for_path(path: str) -> str:
    """Map a supported image extension to its MIME type or fail clearly."""
    mime = _MIME_BY_EXTENSION.get(Path(path).suffix.lower())
    if mime is None:
        raise GwscliError(
            f"Unsupported image format {Path(path).suffix!r}; "
            f"use one of {', '.join(sorted(_MIME_BY_EXTENSION))}."
        )
    return mime


def _run(
    arguments: list[str],
    *,
    operation: str,
    timeout: float,
    executable: str | None,
) -> Any:
    """Run a confirmed upload and replace auth failures with manual guidance."""
    try:
        return run_gwscli_json(
            arguments,
            operation=operation,
            timeout=timeout,
            executable=executable,
            confirm=True,
        )
    except GwscliError as error:
        if is_auth_message(str(error)):
            raise GwscliError(auth_guidance(operation)) from error
        raise


__all__ = [
    "ImageLoader",
]
