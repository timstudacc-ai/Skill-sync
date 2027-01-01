"""Translate gwscli CLI failures into the wrapper's typed error hierarchy."""

from __future__ import annotations

from gwscli_wrapper.cli_runner import is_auth_message
from gwscli_wrapper.reading_docs import GwscliError

from ..domain.errors import (
    AuthenticationError,
    ExternalToolError,
    NlmWikiError,
    RemoteStateError,
)


def translate_drive_error(
    error: GwscliError,
    operation: str,
) -> NlmWikiError:
    """Classify a gwscli failure into a layer error with a stable report code.

    Args:
        error: Failure raised by the Drive operations layer.
        operation: Short label identifying the failed Drive call in messages
            and error details.

    Returns:
        `AuthenticationError` with manual login guidance for auth failures,
        `RemoteStateError` for ambiguous duplicate matches, or
        `ExternalToolError` for tool, timeout, and unrecognized failures.

    Note:
        Classification reads message text because gwscli exposes no structured
        error codes. The auth message carries the exact login command because
        the wrapper never starts a login flow itself.
    """
    message = str(error)
    lowered = message.lower()
    if is_auth_message(message):
        return AuthenticationError(
            f"gwscli {operation} failed because Google authentication is "
            "missing or expired. Run `gwscli auth login` manually in your "
            f"terminal, then rerun this command. Details: {message}",
            code="auth_expired",
            details={"tool": "gwscli", "operation": operation},
        )
    if "multiple drive files match" in lowered:
        return RemoteStateError(
            message,
            code="duplicate_remote_entry",
            details={"operation": operation},
        )
    if "not found on path" in lowered:
        return ExternalToolError(
            message,
            code="gwscli_not_found",
            details={"tool": "gwscli", "operation": operation},
        )
    if "timed out" in lowered:
        return ExternalToolError(
            message,
            code="gwscli_timeout",
            details={"tool": "gwscli", "operation": operation},
        )
    return ExternalToolError(
        message,
        code="gwscli_error",
        details={"tool": "gwscli", "operation": operation},
    )
