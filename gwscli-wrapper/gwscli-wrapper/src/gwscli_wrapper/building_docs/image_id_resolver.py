"""Drive id interpretation and publishing (ImageIdResolver service)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..reading_docs import GwscliError, run_gwscli_json

_DIRECT_DOWNLOAD_URL = "https://drive.google.com/uc?export=download&id={file_id}"


class ImageIdResolver:
    """Turns an uploaded File payload into a Docs-insertable URI."""

    def __init__(self, timeout: float, executable: str | None = None) -> None:
        self._timeout = timeout
        self._executable = executable

    def resolve(self, file_payload: Mapping[str, Any]) -> str:
        if not isinstance(file_payload, Mapping):
            raise GwscliError("Drive upload payload must be a JSON object.")
        file_id = file_payload.get("id")
        if not isinstance(file_id, str) or not file_id.strip():
            raise GwscliError("Drive upload response is missing a non-empty file id.")
        _run(
            [
                "drive",
                "share_file",
                "--fileId",
                file_id,
                "--permissionId",
                "anyoneWithLink",
                "--role",
                "reader",
            ],
            operation="Drive share",
            timeout=self._timeout,
            executable=self._executable,
        )
        return _DIRECT_DOWNLOAD_URL.format(file_id=file_id)


def _run(
    arguments: list[str],
    *,
    operation: str,
    timeout: float,
    executable: str | None,
) -> Any:
    try:
        return run_gwscli_json(
            arguments, operation=operation, timeout=timeout, executable=executable
        )
    except GwscliError as error:
        from ..writing_docs.document_writer import _auth_guidance, _is_auth_message

        if _is_auth_message(str(error)):
            raise GwscliError(_auth_guidance(operation)) from error
        raise


__all__ = [
    "ImageIdResolver",
]
